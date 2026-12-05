### Energy rules: automatic switching

- Rules can now be set to **Automatic**: when such a rule wins for a device, RoomControl switches it. Rules on **Advice** keep only showing what they would do. The car's rule stays on Advice, because the charging station can't be switched.
- RoomControl takes the device over while the rule wins and remembers its state from before. When the rule lets go, the device goes back to what Planning wants, else to that earlier state. While a rule controls a device, Planning leaves it alone.
- **Careful switching** per rule (wizard step 3): minimum time on and off (default 10 minutes each), at most a number of switches an hour (default 4), and how long switching by hand goes first (empty: the default on the Rules tab).
- Switching by hand always goes first: a person switching the device, or any change RoomControl did not make while a rule controls it (e.g. an automation), stops the rule for the hold time and nothing is put back. Safety (device unavailable, a switch that may never go off) goes before everything.
- **Overview** shows a card "Controlled by energy rules" with each device a rule controls, the rule, a guard that holds it back, and **Why?** with the layers that won and lost.
- Energy › Debug › Rules logs every switch, hand-back and guard that holds a switch back.
