### House outline from the BAG
- Indeling (edit mode): **Huis uit de BAG** fetches the outline of your house from the Dutch register of buildings (BAG, at PDOK), only when you press the button: your home location goes to PDOK once, then only the outline is kept.
- Check step: the building with its neighbours, size, building year and the front facade (the free wall nearest the address, facing e.g. east 93°); tap another wall to make it the front, or another building if it is not yours.
- The outline becomes the outer wall in the Indeling on every floor, true to size (1 m = 40 px), turned square with a north arrow and the direction of each free wall; move it with the arrow buttons, fetch again or remove it.
- Screens: with the house known, each screen picks its facade (front · back · left · right, with the compass direction) instead of a direction of its own; the compass in the Screens card shows the real house shape. Outside the Netherlands nothing changes: screens keep their own direction.
- New websocket command `roomcontrol/house_bag`; general setting `house` (`house.py`).
