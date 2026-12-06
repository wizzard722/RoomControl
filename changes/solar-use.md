### Use your own sun after net metering

Net metering ends on 1 January 2027: from then on a kWh you use yourself is worth much more than one you send back. RoomControl now tells you when power is best used (advice only, nothing is switched for this).

- New binary sensor **Good moment to use power** ("Goed moment voor stroom") on the General device: on while the sun gives more than the house uses (the real surplus over the phases, else the expected one), the price is negative, or it is one of the cheapest quarters of the coming day. Attributes: reason, solar power to spare, the next sun stretch and the start advice. Use it on dashboards, NSPanels and in automations.
- New home page card **Use your own sun**: good moment now or the next sun stretch (expected sun minus the house's usual use per hour), and start advice for devices with a learned program that RoomControl does not switch itself (WashData devices and metered "task" switches such as a dishwasher), e.g. "Start 13:00 (ready 15:00) · 92% on sun · € 0.21 cheaper than now". The car gets plug-in advice while it is not plugged in, before the time it is usually needed.
- New general settings card **Use your own sun**: how much sun must be left over for a good moment (default 300 W) and an optional daily message when a sun stretch starts and a device is best started now (sent where device messages go).
