package main

import (
	"database/sql"
	"encoding/xml"
	"fmt"
	"log"
	"os"
	"strconv"
	"time"

	_ "github.com/lib/pq"
	"github.com/streadway/amqp"
)

const queueName = "import_queue"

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

// publisher sends import messages on one channel and counts them
type publisher struct {
	ch   *amqp.Channel
	sent int
}

func (p *publisher) publish(entityName string, message string) error {
	err := p.ch.Publish(
		"",        // Exchange
		queueName, // Routing key
		false,     // Mandatory
		false,     // Immediate
		amqp.Publishing{
			ContentType: "text/plain",
			Body:        []byte(fmt.Sprintf("Import %s: %s", entityName, message)),
		},
	)
	if err != nil {
		return fmt.Errorf("publishing %s %q: %w", entityName, message, err)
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

		// Parse the XML data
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

// Function to mark a file as migrated
func markFileAsMigrated(db *sql.DB, fileName string) {
	_, err := db.Exec("UPDATE public.imported_documents SET migrated = TRUE WHERE file_name = $1", fileName)
	if err != nil {
		fmt.Printf("Error updating migration status for file %s: %v\n", fileName, err)
	} else {
		fmt.Printf("File %s marked as migrated.\n", fileName)
	}
}

func processWineReviews(wineReviews WineReviews, p *publisher) error {
	tasterNames := make(map[int]string, len(wineReviews.Tasters))
	for _, taster := range wineReviews.Tasters {
		tasterNames[taster.ID] = taster.Name
		if err := p.publish("Taster", fmt.Sprintf("%s, %s", taster.Name, taster.Twitter_handle)); err != nil {
			return err
		}
	}

	wineryNames := make(map[int]string, len(wineReviews.Wineries))
	for _, winery := range wineReviews.Wineries {
		wineryNames[winery.ID] = winery.Name
		if err := p.publish("Winery", winery.Name); err != nil {
			return err
		}
	}

	for _, country := range wineReviews.Countries {
		if err := p.publish("Country", country.Name); err != nil {
			return err
		}

		for _, province := range country.Provinces {
			if err := p.publish("Province", fmt.Sprintf("%s, %s ", province.Name, country.Name)); err != nil {
				return err
			}

			for _, wine := range province.Wines {
				wineMessage := fmt.Sprintf("%s, %d, %s, %s, %s, %s, %s",
					wine.Name, wine.Points, wine.Price, wine.Variety, province.Name,
					nameOr(tasterNames, wine.TasterRef, "Unknown Taster"),
					nameOr(wineryNames, wine.WineryRef, "Unknown Winery"))
				if err := p.publish("Wine", wineMessage); err != nil {
					return err
				}
			}
		}
	}
	return nil
}

// nameOr returns the name with the given id, or fallback if there's none
func nameOr(names map[int]string, id int, fallback string) string {
	if name, ok := names[id]; ok {
		return name
	}
	return fallback
}

func CheckError(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

func pollingInterval() time.Duration {
	if seconds, err := strconv.Atoi(os.Getenv("POLLING_FREQ")); err == nil && seconds > 0 {
		return time.Duration(seconds) * time.Second
	}
	return 30 * time.Second
}

func main() {
	fmt.Println("Connecting to db.... ")
	connStr := "host=db-xml user=is password=is dbname=is sslmode=disable"
	db, err := sql.Open("postgres", connStr)
	CheckError(err)
	defer db.Close()

	if err := db.Ping(); err != nil {
		log.Fatal(err)
	}

	fmt.Println("\nSuccessfully connected to the database!")

	// One AMQP connection and channel for everything the watcher sends
	conn, err := amqp.Dial("amqp://is:is@rabbitMQ:5672/is")
	CheckError(err)
	defer conn.Close()

	ch, err := conn.Channel()
	CheckError(err)
	defer ch.Close()

	_, err = ch.QueueDeclare(
		queueName,
		false, // Durable
		false, // Delete when unused
		false, // Exclusive
		false, // No-wait
		nil,   // Arguments
	)
	CheckError(err)

	interval := pollingInterval()
	for {
		checkUnmigratedFiles(db, ch)
		time.Sleep(interval)
	}
}
