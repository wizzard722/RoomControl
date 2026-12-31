### Dim stays on after a restart
- A room you put on **Dim** went back to normal brightness when Home Assistant restarted: at startup **All dim** switched every room back when not all rooms were dimmed. Each room now keeps its own Dim.
- **All dim follows the alarm**: at startup the alarm only switches All dim when its state changed while Home Assistant was down (disarmed → all back, Armed Home → all dim). Before, a disarmed alarm always ended Dim.
- Time slots that started or ended while Home Assistant was down still count.
