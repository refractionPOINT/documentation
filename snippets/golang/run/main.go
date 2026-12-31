package main

import (
	"fmt"

	limacharlie "github.com/refractionPOINT/go-limacharlie/limacharlie"
)

func main() {
	org, err := limacharlie.NewOrganizationFromClientOptions(limacharlie.ClientOptions{
		OID:    "YOUR_OID",
		APIKey: "YOUR_API_KEY",
	}, nil)
	if err != nil {
		panic(err)
	}

	// The Go SDK's Query takes the full LCQL string (time range included) and
	// runs it through the Search API. LIMIT, after the filter, caps the rows.
	resp, err := org.Query(limacharlie.QueryRequest{
		Query:  "-1h | * | * | event/FILE_PATH ends with '.exe' LIMIT 1000",
		Stream: "event",
	})
	if err != nil {
		panic(err)
	}
	if resp.Partial != nil {
		fmt.Println("incomplete results:", resp.Partial.Reasons)
	}
	for _, r := range resp.Results {
		fmt.Println(r["data"])
	}
}
