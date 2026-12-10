# Network protocol - Buzzosaurus

Communicates in **JSON on WebSocket**. The server is the only source of truth for the buzz timing.
It adds the timestamp when the buzz is received, never the client.

## Messages Client → Serveur

### `join`
Once when a player joins.
```json
{"type": "join", "name": "Zac"}
```

### `buzz`
When a player uses the buzz button.
```json
{"type": "buzz"}
```
- Ignored if the player already buzzed. 
- Server takes the timestamp, not the client.

## Messages Serveur → Client

### `player_list`
Sent to every client, on join/quit
```json
{"type": "player_list", "players": ["Zac", "Poppy"]}
```

### `buzz_result`
Sent to everyone for each valid `buzz`. Contains the full ranking, the winner, and details of the newly processed buzz. `delta_ms` is measured from the first buzz in the round; the first buzz has a delta of `0`.
```json
{
  "type": "buzz_result",
  "winner": "Zac",
  "ranking": [
    {"name": "Zac", "delta_ms": 0},
    {"name": "Poppy", "delta_ms": 142}
  ],
  "current_buzz": {"name": "Poppy", "delta_ms": 142}
}
```
`current_buzz` identifies the buzz represented by this message. Clients use it to display the latest player's result; it is present for every valid buzz.

### `reset`
Sent to everyone when the admin resets the round. Erase the ranking on the server. Clients can buzz again.
```json
{"type": "reset"}
```
