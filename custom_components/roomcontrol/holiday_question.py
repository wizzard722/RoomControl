"""The holiday question ("Feestdagvraag"): use the heating's holiday schedule?

On Christmas (24, 25 and 26 December, one answer for the three days) and on
New Year's Eve (31 December, its own answer) the switch "Holiday schedule"
(Feestdagschema) goes off, and the chosen NSPanels ask every hour from 9:00
to 20:00, until there is an answer:

- Yes (the panel's button, or the switch on by hand): the switch goes on and
  these days are a holiday for the heating, also without a holiday calendar;
- No (OK on the panel, or the switch off by hand): the switch stays off.

After the last day the switch gets the state back it had before. Home
Assistant shows the question as a melding too, for the panels that can't
answer.

The panels are those of the General setting "nspanel" → "sources" → "holiday"
(see nspanel.py: `holiday_entries`). Without a panel, or without a holiday schedule
in the heating, nothing is asked and the switch is left alone.

Panels: NSPanel Control's action nspanel_easy.notify, per panel; its event
nspanel_easy_message_closed brings the answer. A message with the same id
takes the place of the one before, so the confirmation closes the question on
the other panels; closing the confirmation sends the event again.
"""
from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

from homeassistant.components import persistent_notification
from homeassistant.core import CALLBACK_TYPE, Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send
from homeassistant.helpers.event import async_track_time_change
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import DOMAIN, SIGNAL_CONFIG_UPDATED, SIGNAL_HOLIDAY_SCHEDULE
from .data import rc_data
from .heating import has_holiday_schedule
from .house_debug import hlog
from .nspanel import PANEL_PLATFORM, holiday_entries

_LOGGER = logging.getLogger(__name__)

# Day → the day its answer belongs to.
DAYS = {"12-24": "12-24", "12-25": "12-24", "12-26": "12-24", "12-31": "12-31"}
HOURS = range(9, 21)
QUESTION_ID = "feestdagvraag"
NOTIFICATION_ID = f"{DOMAIN}_holiday_question"
EVENT_CLOSED = "nspanel_easy_message_closed"
ANSWERS = {"action": True, "ok": False}  # "timeout" and "cleared": no answer

_TEXT = {
    "nl": {
        "title": "Feestdagschema aanzetten?",
        "message": "Wil je het feestdagschema voor de verwarming? Ja = aanzetten, OK = niet aanzetten.",
        "ha": "Wil je het feestdagschema voor de verwarming? Antwoord op een NSPanel, of zet de schakelaar "
              "Feestdagschema aan (ja) of uit (nee).",
        "yes": "Ja",
        "done": "Feestdagschema",
        "done_yes": "Je koos Ja.",
        "done_no": "Het feestdagschema blijft uit.",
    },
    "en": {
        "title": "Turn on the holiday schedule?",
        "message": "Do you want the holiday schedule for the heating? Yes = turn on, OK = leave off.",
        "ha": "Do you want the holiday schedule for the heating? Answer on an NSPanel, or turn the switch "
              "Holiday schedule on (yes) or off (no).",
        "yes": "Yes",
        "done": "Holiday schedule",
        "done_yes": "You chose Yes.",
        "done_no": "The holiday schedule stays off.",
    },
}


@callback
def set_holiday_schedule(hass: HomeAssistant, on: bool) -> None:
    """The switch Feestdagschema on or off; tells the switch and the heating."""
    rc_data(hass)["holiday_schedule"] = on
    async_dispatcher_send(hass, SIGNAL_HOLIDAY_SCHEDULE)


class HolidayQuestion:
    """Asks on the days of DAYS and keeps the answer."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, 1, f"{DOMAIN}.holiday_question")
        # While asking or answered: {"period": first day, "answer": bool | None, "before": the switch before it}
        self.state: dict[str, Any] = {}
        self._unsubs: list[CALLBACK_TYPE] = []

    async def async_load(self) -> None:
        self.state = await self._store.async_load() or {}

    @callback
    def start(self) -> None:
        self._unsubs = [
            async_track_time_change(self.hass, self._on_hour, minute=0, second=0),
            async_dispatcher_connect(self.hass, SIGNAL_CONFIG_UPDATED, self._sync),
            self.hass.bus.async_listen(EVENT_CLOSED, self._on_closed),
        ]
        self._sync()

    @callback
    def stop(self) -> None:
        for unsub in self._unsubs:
            unsub()
        self._unsubs.clear()

    @property
    def said_yes(self) -> bool:
        """Today is a holiday for the heating, because someone said so."""
        return self.state.get("answer") is True

    def _period(self) -> str | None:
        """The period of today ("2027-12-24"), None when there is nothing to ask."""
        now = dt_util.now()
        first = DAYS.get(now.strftime("%m-%d"))
        if first is None or not holiday_entries(self.hass) or not has_holiday_schedule(self.hass):
            return None
        return f"{now.year}-{first}"

    @callback
    def _save(self) -> None:
        self.hass.async_create_task(self._store.async_save(self.state))

    @callback
    def _sync(self, *_: Any) -> None:
        """Begin or end a period; during one the switch follows the answer."""
        period = self._period()
        if period == self.state.get("period"):
            if period and rc_data(self.hass).get("holiday_schedule", True) != self.said_yes:
                set_holiday_schedule(self.hass, self.said_yes)  # not stored in time before a restart
            return
        before = self.state.get("before", rc_data(self.hass).get("holiday_schedule", True))
        self.state = {"period": period, "answer": None, "before": before} if period else {}
        self._save()
        persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)
        set_holiday_schedule(self.hass, False if period else before)

    @callback
    def _on_hour(self, now: datetime) -> None:
        self._sync()
        if not self.state or self.state["answer"] is not None or dt_util.as_local(now).hour not in HOURS:
            return
        text = self._text()
        persistent_notification.async_create(self.hass, text["ha"], title=text["title"], notification_id=NOTIFICATION_ID)
        hlog(self.hass, "heating", "info", "holiday_ask")
        self._send({"title": text["title"], "message": text["message"], "action": text["yes"],
                    "level": "warning", "timeout": 3600})

    @callback
    def _on_closed(self, event: Event) -> None:
        """A panel's message closed: only the first answer counts (the confirmation closes too)."""
        on = ANSWERS.get(event.data.get("reason", ""))
        if event.data.get("id") == QUESTION_ID and on is not None and self.state and self.state["answer"] is None:
            self.answer(on)

    @callback
    def answer(self, on: bool) -> None:
        """Yes or no, from a panel or by the switch (also to change it later)."""
        if not self.state:  # no question today: just the switch
            set_holiday_schedule(self.hass, on)
            return
        first = self.state["answer"] is None
        self.state["answer"] = on
        self._save()
        set_holiday_schedule(self.hass, on)
        if not first:
            return
        persistent_notification.async_dismiss(self.hass, NOTIFICATION_ID)
        hlog(self.hass, "heating", "on" if on else "off", "holiday_yes" if on else "holiday_no")
        text = self._text()
        self._send({"title": text["done"], "message": text["done_yes" if on else "done_no"], "timeout": 10})

    def _text(self) -> dict[str, str]:
        return _TEXT["nl" if (self.hass.config.language or "").lower().startswith("nl") else "en"]

    @callback
    def _send(self, message: dict[str, Any]) -> None:
        self.hass.async_create_task(self._async_send({"id": QUESTION_ID, **message}))

    async def _async_send(self, message: dict[str, Any]) -> None:
        if not self.hass.services.has_service(PANEL_PLATFORM, "notify"):
            _LOGGER.debug("Holiday question: no action %s.notify", PANEL_PLATFORM)
            return
        for entry_id in holiday_entries(self.hass).values():
            try:
                await self.hass.services.async_call(
                    PANEL_PLATFORM, "notify", {"config_entry_id": entry_id, **message}, blocking=True)
            except Exception as err:  # noqa: BLE001 - one panel that fails must not stop the rest
                _LOGGER.warning("Holiday question: a panel refused the message: %s", err)
