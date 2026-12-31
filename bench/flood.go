// Sends batches of events the way an SDK does, over many connections at once, and then waits until the server
// can answer questions about them. It works for Bloodstat and for PostHog.
//
//	bloodstat demo --print --events 200000 > events.jsonl
//	go run bench/flood.go -url http://localhost:7777 -token phc_… -key … -file events.jsonl
package main

import (
	"bufio"
	"bytes"
	"compress/gzip"
	"encoding/json"
	"flag"
	"fmt"
	"io"
	"net/http"
	"os"
	"sort"
	"sync"
	"sync/atomic"
	"time"
)

var (
	base    = flag.String("url", "http://localhost:7777", "address of the server")
	token   = flag.String("token", "", "project token")
	key     = flag.String("key", "", "key for questions")
	project = flag.String("project", "1", "project id")
	file    = flag.String("file", "events.jsonl", "batches, one on a line")
	conns   = flag.Int("conns", 32, "connections")
	rounds  = flag.Int("rounds", 1, "how many times to send the file")
	plain   = flag.Bool("plain", false, "don't zip the batches")
	wait    = flag.Duration("wait", 10*time.Minute, "how long to wait for the events to show")
)

func count(c *http.Client) (int, error) {
	body := []byte(`{"query":{"kind":"HogQLQuery","query":"SELECT count() FROM events"},"refresh":"force_blocking"}`)
	r, _ := http.NewRequest("POST", *base+"/api/projects/"+*project+"/query/", bytes.NewReader(body))
	r.Header.Set("Authorization", "Bearer "+*key)
	r.Header.Set("Content-Type", "application/json")
	resp, err := c.Do(r)
	if err != nil {
		return 0, err
	}
	defer resp.Body.Close()
	var a struct{ Results [][]float64 }
	if err := json.NewDecoder(resp.Body).Decode(&a); err != nil || len(a.Results) == 0 {
		return 0, fmt.Errorf("no answer: %v", err)
	}
	return int(a.Results[0][0]), nil
}

func main() {
	flag.Parse()
	f, err := os.Open(*file)
	if err != nil {
		panic(err)
	}
	var bodies [][]byte
	var sizes []int
	events, raw, sent := 0, 0, 0
	in := bufio.NewReaderSize(f, 1<<20)
	for {
		line, err := in.ReadBytes('\n')
		if len(line) > 2 {
			line = bytes.Replace(bytes.TrimSpace(line), []byte(`"api_key":"phc_demo"`), []byte(`"api_key":"`+*token+`"`), 1)
			line = bytes.ReplaceAll(line, []byte(`"token":"phc_demo"`), []byte(`"token":"`+*token+`"`))
			// As live events, not as an import.
			line = bytes.Replace(line, []byte(`"historical_migration":true,`), nil, 1)
			n := bytes.Count(line, []byte(`{"uuid":"`))
			body := line
			if !*plain {
				var b bytes.Buffer
				z, _ := gzip.NewWriterLevel(&b, 6)
				z.Write(line)
				z.Close()
				body = b.Bytes()
			}
			bodies, sizes = append(bodies, body), append(sizes, n)
			events, raw, sent = events+n, raw+len(line), sent+len(body)
		}
		if err != nil {
			break
		}
	}
	client := &http.Client{Transport: &http.Transport{MaxIdleConnsPerHost: *conns, MaxConnsPerHost: *conns, DisableCompression: true}, Timeout: time.Minute}
	before, err := count(client)
	if err != nil {
		fmt.Println("can't ask:", err)
		os.Exit(1)
	}
	total := events * *rounds
	fmt.Printf("%d requests with %d events, %d bytes of JSON each, %d connections\n", len(bodies)**rounds, total, raw/events, *conns)

	var next, accepted, failed atomic.Int64
	took := make([][]float64, *conns)
	var wg sync.WaitGroup
	start := time.Now()
	for c := 0; c < *conns; c++ {
		wg.Add(1)
		go func(c int) {
			defer wg.Done()
			for {
				i := int(next.Add(1)) - 1
				if i >= len(bodies)**rounds {
					return
				}
				i %= len(bodies)
				t := time.Now()
				r, _ := http.NewRequest("POST", *base+"/batch/", bytes.NewReader(bodies[i]))
				r.Header.Set("Content-Type", "application/json")
				if !*plain {
					r.Header.Set("Content-Encoding", "gzip")
				}
				resp, err := client.Do(r)
				if err != nil {
					failed.Add(int64(sizes[i]))
					continue
				}
				io.Copy(io.Discard, resp.Body)
				resp.Body.Close()
				if resp.StatusCode == 200 {
					accepted.Add(int64(sizes[i]))
				} else {
					failed.Add(int64(sizes[i]))
				}
				took[c] = append(took[c], time.Since(t).Seconds()*1000)
			}
		}(c)
	}
	wg.Wait()
	send := time.Since(start)
	var all []float64
	for _, t := range took {
		all = append(all, t...)
	}
	sort.Float64s(all)
	fmt.Printf("accepted  %d events in %.2f s: %.0f a second (%d failed). A request took %.1f ms, or %.1f ms for the slowest 1%%\n", accepted.Load(), send.Seconds(), float64(accepted.Load())/send.Seconds(), failed.Load(), all[len(all)/2], all[len(all)*99/100])
	for time.Since(start) < *wait {
		n, err := count(client)
		if err == nil && n-before >= int(accepted.Load()) {
			done := time.Since(start)
			fmt.Printf("countable %d events after %.2f s: %.0f a second\n", n-before, done.Seconds(), float64(n-before)/done.Seconds())
			return
		}
		if done := time.Since(start); done > 5*time.Second {
			fmt.Printf("  %.0f s: %d of %d\n", done.Seconds(), n-before, accepted.Load())
			time.Sleep(5 * time.Second)
		} else {
			time.Sleep(20 * time.Millisecond)
		}
	}
	fmt.Println("gave up waiting")
}
