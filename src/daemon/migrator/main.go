// Migrator: takes the messages the watcher sends and creates each entity through the
// entities API.
package main

import (
	"errors"
	"fmt"
	"log"
	"net/url"
	"os"
	"strconv"
	"sync"
	"sync/atomic"
	"time"

	"github.com/streadway/amqp"
	"gopkg.in/resty.v1"
)

const (
	ImportQueue = "import_queue"
	// Messages the migrator gives up on are moved here, to be looked at later
	FailedQueue = "import_queue.failed"
	APIURL      = "http://api-entities:8080"

	// How many times a message is tried before it's moved to the failed queue
	maxAttempts = 5
	// The wait before the second try; it doubles after each failed try
	firstRetryDelay = 500 * time.Millisecond
)

// The entities API endpoint for each message type. The watcher sends the body in the shape
// the API expects, so the migrator only has to pick the endpoint.
var endpoints = map[string]string{
	"Country":  "country",
	"Province": "province",
	"Taster":   "taster",
	"Winery":   "winery",
	"Wine":     "wine",
}

var client = resty.New()

func checkError(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

// mustGetenv returns the environment variable, or stops the migrator if it isn't set
func mustGetenv(name string) string {
	value := os.Getenv(name)
	if value == "" {
		log.Fatalf("%s is not set", name)
	}
	return value
}

// apiError is a response from the entities API that isn't a success
type apiError struct {
	status int
	detail string
}

func (e *apiError) Error() string {
	return fmt.Sprintf("API returned %d: %s", e.status, e.detail)
}

// retryable tells whether trying again could succeed. Network errors, server errors (such as
// two workers creating the same entity at once) and rate limits are worth retrying. Any other
// response, such as invalid data or a missing province, will fail every time.
func retryable(err error) bool {
	var apiErr *apiError
	if !errors.As(err, &apiErr) {
		return true
	}
	return apiErr.status >= 500 || apiErr.status == 429
}

// callAPI creates the entity in the message through the entities API
func callAPI(message amqp.Delivery) error {
	endpoint, ok := endpoints[message.Type]
	if !ok {
		return &apiError{status: 400, detail: fmt.Sprintf("unsupported entity: %q", message.Type)}
	}

	resp, err := client.R().
		SetHeader("Content-Type", "application/json").
		SetBody(message.Body).
		Post(fmt.Sprintf("%s/%s", APIURL, endpoint))
	if err != nil {
		return err
	}

	if !resp.IsSuccess() {
		return &apiError{status: resp.StatusCode(), detail: string(resp.Body())}
	}
	return nil
}

// counters for the progress lines
type counters struct {
	processed atomic.Int64
	failed    atomic.Int64
}

// handle creates the message's entity, retrying errors that may pass, and then acknowledges the
// message. A message that still fails is rejected, and RabbitMQ moves it to the failed queue.
func handle(message amqp.Delivery, counts *counters) {
	delay := firstRetryDelay
	for attempt := 1; ; attempt++ {
		err := callAPI(message)
		if err == nil {
			if err := message.Ack(false); err != nil {
				log.Printf("Error acknowledging message: %v", err)
			}
			break
		}

		if !retryable(err) || attempt == maxAttempts {
			log.Printf("Giving up on %s %s after %d attempt(s): %v", message.Type, message.Body, attempt, err)
			counts.failed.Add(1)
			if err := message.Nack(false, false); err != nil {
				log.Printf("Error rejecting message: %v", err)
			}
			break
		}

		time.Sleep(delay)
		delay *= 2
	}

	if n := counts.processed.Add(1); n%5000 == 0 {
		fmt.Printf("Processed %d messages, %d failed\n", n, counts.failed.Load())
	}
}

// workerCount is how many messages are sent to the API at once (MIGRATOR_WORKERS, default 8)
func workerCount() int {
	if n, err := strconv.Atoi(os.Getenv("MIGRATOR_WORKERS")); err == nil && n > 0 {
		return n
	}
	return 8
}

func main() {

	fmt.Println("Migrator: Listening for import tasks...")

	brokerURL := url.URL{
		Scheme: "amqp",
		User:   url.UserPassword(mustGetenv("RABBITMQ_DEFAULT_USER"), mustGetenv("RABBITMQ_DEFAULT_PASS")),
		Host:   "rabbitMQ:5672",
		Path:   mustGetenv("RABBITMQ_DEFAULT_VHOST"),
	}
	connection, err := amqp.Dial(brokerURL.String())
	checkError(err)
	defer connection.Close()

	channel, err := connection.Channel()
	checkError(err)
	defer channel.Close()

	// Durable queues, declared the same way as in the watcher. Rejected messages go to FailedQueue.
	_, err = channel.QueueDeclare(FailedQueue, true, false, false, false, nil)
	checkError(err)
	queue, err := channel.QueueDeclare(ImportQueue, true, false, false, false, amqp.Table{
		"x-dead-letter-exchange":    "",
		"x-dead-letter-routing-key": FailedQueue,
	})
	checkError(err)

	workers := workerCount()

	// With manual acks, RabbitMQ only hands over this many unacknowledged messages at a time
	checkError(channel.Qos(workers*4, 0, false))

	messages, err := channel.Consume(
		queue.Name,
		"",
		false, // auto-ack off: a message is acknowledged once the API call is done
		false,
		false,
		false,
		nil,
	)
	checkError(err)

	// Messages of the same type are sent to the API in parallel. When the type changes, the
	// migrator first waits for the messages in flight: a wine needs its province, taster and
	// winery to exist, and the watcher sends those before the wines that use them.
	var counts counters
	var inFlight sync.WaitGroup
	slots := make(chan struct{}, workers)
	currentType := ""

	for message := range messages {
		if message.Type != currentType {
			inFlight.Wait()
			currentType = message.Type
		}

		slots <- struct{}{}
		inFlight.Add(1)
		go func(message amqp.Delivery) {
			defer func() { <-slots; inFlight.Done() }()
			handle(message, &counts)
		}(message)
	}
}
