# Network protocol - Buzzosaurus

The app communicates over WebSockets using JSON messages. The server is the
source of truth for buzz timing: it timestamps a buzz when it receives it,
never using a client-provided timestamp.

## Client → Server

### `join`

Sent when a player submits their chosen name and buzzer color.

```json
{"type": "join", "name": "Zac", "color": "#D32F2F"}
```

- The server trims the name and rejects it if it is blank or already in use.
  Name comparisons are case-insensitive.
- `color` must be a `#RRGGBB` hex value. If omitted, the server uses
  `#1976D2`.
- The server sends a `join_result` response to this client. Only accepted
  players are added to the player list.

### `buzz`

Sent when a registered player uses the buzzer.

```json
{"type": "buzz"}
```

- The server ignores buzzes from unregistered players and repeat buzzes from
  the same player in the current round.
- The server timestamps each accepted buzz when it receives it.

## Server → Client

### `join_result`

Sent only to the client attempting to join, before the updated `player_list`
is broadcast on successful registration.

Accepted:

```json
{"type": "join_result", "accepted": true}
```

Rejected:

```json
{"type": "join_result", "accepted": false, "reason": "name_taken"}
```

Possible rejection reasons are `invalid_name`, `invalid_color`, `already_joined`,
and `name_taken`.

### `player_list`

Broadcast to registered clients when a player joins or disconnects.

```json
{"type": "player_list", "players": ["Zac", "Poppy"]}
```

### `buzz_result`

Broadcast to all registered clients for each accepted buzz. `delta_ms` is
measured from the first buzz in the round; the first buzz has a delta of `0`.
`current_buzz` identifies the buzz represented by this message.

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

The player's color is not included in `buzz_result`; the host's podium uses the
color saved by the server when that player joined and buzzed.

### `reset`

Broadcast when the host resets the round. The server clears the round's buzz
ranking and saved buzzer colors; clients can buzz again.

```json
{"type": "reset"}
```
