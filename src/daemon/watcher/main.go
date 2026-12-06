// Watcher: checks the XML database for documents that haven't been migrated yet and sends
// one RabbitMQ message per entity, for the migrator to create through the entities API.
package main

import (
	"database/sql"
	"encoding/json"
	"encoding/xml"
	"fmt"
	"log"
	"net/url"
	"os"
	"strconv"
	"time"

	_ "github.com/lib/pq"
	"github.com/streadway/amqp"
)

const (
	queueName = "import_queue"
	// Messages the migrator gives up on are moved here, to be looked at later
	failedQueueName = "import_queue.failed"
)

// How often to print progress while publishing a document
const progressEvery = 5000

type Country struct {
	ID        int        `xml:"id,attr"`
	Name      string     `xml:"name,attr"`
	Provinces []Province `xml:"Provinces>Province"`
}

type Province struct {
	ID    int    `xml:"id,attr"`
	Name  string `xml:"name,attr"`
	Wines []Wine `xml:"Wines>Wine"`
}

type Wine struct {
	ID        int    `xml:"id,attr"`
	Name      string `xml:"name,attr"`
	Points    int    `xml:"points,attr"`
	Price     string `xml:"price,attr"`
	Variety   string `xml:"variety,attr"`
	TasterRef int    `xml:"taster_ref,attr"`
	WineryRef int    `xml:"winery_ref,attr"`
}

type Winery struct {
	ID   int    `xml:"id,attr"`
	Name string `xml:"name,attr"`
}

type Taster struct {
	ID             int    `xml:"id,attr"`
	Name           string `xml:"name,attr"`
	Twitter_handle string `xml:"twitter_handle,attr"`
}

type WineReviews struct {
	Countries []Country `xml:"Countries>Country"`
	Tasters   []Taster  `xml:"Tasters>Taster"`
	Wineries  []Winery  `xml:"Wineries>Winery"`
}

// Message bodies, in the shape the entities API expects. The entity type goes in the
// AMQP message's type property.
type countryMessage struct {
	Name string `json:"name"`
}

type provinceMessage struct {
	Name        string `json:"name"`
	CountryName string `json:"country_name"`
}

type tasterMessage struct {
	Name          string  `json:"name"`
	TwitterHandle *string `json:"twitter_handle"`
}

type wineryMessage struct {
	Name string `json:"name"`
}

type wineMessage struct {
	Name         string   `json:"name"`
	Points       int      `json:"points"`
	Price        *float64 `json:"price"`
	Variety      string   `json:"variety"`
	ProvinceName string   `json:"province_name"`
	CountryName  string   `json:"country_name"`
	TasterName   *string  `json:"taster_name"`
	WineryName   string   `json:"winery_name"`
}

// publisher sends import messages on one channel and counts them
type publisher struct {
	ch   *amqp.Channel
	sent int
}

func (p *publisher) publish(entityName string, message any) error {
	body, err := json.Marshal(message)
	if err != nil {
		return fmt.Errorf("encoding %s: %w", entityName, err)
	}
	err = p.ch.Publish(
		"",        // Exchange
		queueName, // Routing key
		false,     // Mandatory
		false,     // Immediate
		amqp.Publishing{
			ContentType:  "application/json",
			DeliveryMode: amqp.Persistent, // kept on disk, so a broker restart doesn't lose it
			Type:         entityName,
			Body:         body,
		},
	)
	if err != nil {
		return fmt.Errorf("publishing %s %s: %w", entityName, body, err)
	}
	p.sent++
	if p.sent%progressEvery == 0 {
		fmt.Printf("Sent %d messages\n", p.sent)
	}
	return nil
}

func checkUnmigratedFiles(db *sql.DB, ch *amqp.Channel) {
	fmt.Println("Checking for unmigrated files...")
	rows, err := db.Query("SELECT file_name, xml FROM public.imported_documents WHERE migrated = FALSE AND deleted = FALSE")
	CheckError(err)
	defer rows.Close()

	for rows.Next() {
		var fileName, xmlData string
		err := rows.Scan(&fileName, &xmlData)
		CheckError(err)

		fmt.Printf("Migrating %s\n", fileName)

		var wineReviews WineReviews
		err = xml.Unmarshal([]byte(xmlData), &wineReviews)
		if err != nil {
			fmt.Printf("Error unmarshalling XML for file %s: %v\n", fileName, err)
			continue
		}

		// Send one message per entity to the broker
		p := &publisher{ch: ch}
		if err := processWineReviews(wineReviews, p); err != nil {
			// Leave the file unmigrated so it's tried again on the next pass
			fmt.Printf("Stopped migrating %s after %d messages: %v\n", fileName, p.sent, err)
			continue
		}
		fmt.Printf("Sent %d messages for %s\n", p.sent, fileName)

		markFileAsMigrated(db, fileName)
	}
}

// markFileAsMigrated stops the document from being sent again on the next check
func markFileAsMigrated(db *sql.DB, fileName string) {
	_, err := db.Exec("UPDATE public.imported_documents SET migrated = TRUE WHERE file_name = $1", fileName)
	if err != nil {
		fmt.Printf("Error updating migration status for file %s: %v\n", fileName, err)
	} else {
		fmt.Printf("File %s marked as migrated.\n", fileName)
	}
}

// processWineReviews sends the entities in the order the migrator needs them: tasters and
// wineries first, then each country followed by its provinces and their wines, because a wine
// refers to all of them.
func processWineReviews(wineReviews WineReviews, p *publisher) error {
	tasterNames := make(map[int]string, len(wineReviews.Tasters))
	for _, taster := range wineReviews.Tasters {
		tasterNames[taster.ID] = taster.Name
		if err := p.publish("Taster", tasterMessage{Name: taster.Name, TwitterHandle: optional(taster.Twitter_handle)}); err != nil {
			return err
		}
	}

	wineryNames := make(map[int]string, len(wineReviews.Wineries))
	for _, winery := range wineReviews.Wineries {
		wineryNames[winery.ID] = winery.Name
		if err := p.publish("Winery", wineryMessage{Name: winery.Name}); err != nil {
			return err
		}
	}

	for _, country := range wineReviews.Countries {
		if err := p.publish("Country", countryMessage{Name: country.Name}); err != nil {
			return err
		}

		for _, province := range country.Provinces {
			if err := p.publish("Province", provinceMessage{Name: province.Name, CountryName: country.Name}); err != nil {
				return err
			}

			for _, wine := range province.Wines {
				price, err := parsePrice(wine.Price)
				if err != nil {
					return fmt.Errorf("wine %q: %w", wine.Name, err)
				}
				message := wineMessage{
					Name:         wine.Name,
					Points:       wine.Points,
					Price:        price,
					Variety:      wine.Variety,
					ProvinceName: province.Name,
					CountryName:  country.Name,
					TasterName:   optional(tasterNames[wine.TasterRef]),
					WineryName:   nameOr(wineryNames, wine.WineryRef, "Unknown Winery"),
				}
				if err := p.publish("Wine", message); err != nil {
					return err
				}
			}
		}
	}
	return nil
}

// optional returns nil for an empty string, so it's sent as JSON null
func optional(value string) *string {
	if value == "" {
		return nil
	}
	return &value
}

// parsePrice returns nil when the review has no price
func parsePrice(value string) (*float64, error) {
	if value == "" {
		return nil, nil
	}
	price, err := strconv.ParseFloat(value, 64)
	if err != nil {
		return nil, fmt.Errorf("invalid price %q", value)
	}
	return &price, nil
}

// nameOr returns the name with the given id, or fallback if there's none
func nameOr(names map[int]string, id int, fallback string) string {
	if name, ok := names[id]; ok {
		return name
	}
	return fallback
}

// declareQueues declares the import queue and the queue its rejected messages go to. Both are
// durable, so they survive a broker restart. The migrator declares them the same way.
func declareQueues(ch *amqp.Channel) error {
	if _, err := ch.QueueDeclare(failedQueueName, true, false, false, false, nil); err != nil {
		return err
	}
	_, err := ch.QueueDeclare(queueName, true, false, false, false, amqp.Table{
		"x-dead-letter-exchange":    "",
		"x-dead-letter-routing-key": failedQueueName,
	})
	return err
}

func CheckError(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

// mustGetenv returns the environment variable, or stops the watcher if it isn't set
func mustGetenv(name string) string {
	value := os.Getenv(name)
	if value == "" {
		log.Fatalf("%s is not set", name)
	}
	return value
}

func pollingInterval() time.Duration {
	if seconds, err := strconv.Atoi(os.Getenv("POLLING_FREQ")); err == nil && seconds > 0 {
		return time.Duration(seconds) * time.Second
	}
	return 30 * time.Second
}

func main() {
	fmt.Println("Connecting to db.... ")
	dbURL := url.URL{
		Scheme:   "postgres",
		User:     url.UserPassword(mustGetenv("POSTGRES_USER"), mustGetenv("POSTGRES_PASSWORD")),
		Host:     "db-xml:5432",
		Path:     mustGetenv("POSTGRES_DB"),
		RawQuery: "sslmode=disable",
	}
	db, err := sql.Open("postgres", dbURL.String())
	CheckError(err)
	defer db.Close()

	if err := db.Ping(); err != nil {
		log.Fatal(err)
	}

	fmt.Println("\nSuccessfully connected to the database!")

	// One AMQP connection and channel for everything the watcher sends
	brokerURL := url.URL{
		Scheme: "amqp",
		User:   url.UserPassword(mustGetenv("RABBITMQ_DEFAULT_USER"), mustGetenv("RABBITMQ_DEFAULT_PASS")),
		Host:   "rabbitMQ:5672",
		Path:   mustGetenv("RABBITMQ_DEFAULT_VHOST"),
	}
	conn, err := amqp.Dial(brokerURL.String())
	CheckError(err)
	defer conn.Close()

	ch, err := conn.Channel()
	CheckError(err)
	defer ch.Close()

	CheckError(declareQueues(ch))

	interval := pollingInterval()
	for {
		checkUnmigratedFiles(db, ch)
		time.Sleep(interval)
	}
}
