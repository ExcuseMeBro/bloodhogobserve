#!/bin/sh
# Starts a real server, sends it events as an app would, and asks about them: sh bench/try.sh ./bloodstat
set -eu
bin=$1; port=${PORT:-7871}; dir=$(mktemp -d); key=key_try
BLOODSTAT_KEY=$key "$bin" --data "$dir/data" --port "$port" > "$dir/out" 2>&1 & pid=$!
trap 'kill $pid 2>/dev/null || true; rm -rf "$dir"' EXIT
base=http://localhost:$port; i=0
until curl -fs "$base/health" > /dev/null 2>&1; do i=$((i + 1)); [ $i -lt 100 ] || { cat "$dir/out"; exit 1; }; sleep .05; done
token=$(grep Token "$dir/out" | awk '{print $2}')
ask() { curl -fsS "$base/api/projects/1/query/" -H "Authorization: Bearer $key" -d "{\"query\": \"$1\"}"; }
want() { case "$2" in *"$3"*) echo "ok   $1" ;; *) echo "FAIL $1: $(printf %.300s "$2")"; exit 1 ;; esac; }

"$bin" demo --print --events 20000 | sed "s/phc_demo/$token/g" > "$dir/events"; lines=0
while IFS= read -r line; do printf %s "$line" | gzip | curl -fsS -o /dev/null "$base/batch/" -H 'Content-Encoding: gzip' --data-binary @-; lines=$((lines + 1)); [ $lines -lt 40 ] || break; done < "$dir/events"
made=$(head -40 "$dir/events" | grep -o '{"uuid":"' | wc -l | tr -d ' ')
want "$made events arrived" "$(ask 'SELECT count() FROM events')" "[[$made]]"
want "the SDK gets its script" "$(curl -fsSI --compressed "$base/static/array.js" -X GET | tr -d '\r' | grep -i '^content-type')" javascript
want "the dashboard asks for the key" "$(curl -sS -o /dev/null -w '%{http_code}' "$base/")" 303
want "the dashboard opens" "$(curl -fsSL -c "$dir/jar" -b "$dir/jar" "$base/login?key=$key")" "page views"
"$bin" import "$dir/events" "$dir/events" --data "$dir/twice" 2> /dev/null; "$bin" import - --data "$dir/twice" < "$dir/events" 2> /dev/null
want "a file counts once, however often it is imported" "$("$bin" ask 'SELECT count() - uniq(uuid), count() > 10000 FROM events' --data "$dir/twice" --json)" "[[0,true]]"
kill $pid; wait $pid || true
want "it stops in order" "$(cat "$dir/out")" "Everything is saved"
want "nothing is lost after a restart" "$("$bin" ask 'SELECT count() FROM events' --data "$dir/data" --json)" "[[$made]]"
