"""Put the focus on a part's card (P5-T05b: a click or Enter on an issue names its part)."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QWidget

from ctstudio.gui.views.component_card import ComponentCard


def focus_card(cards: dict[str, ComponentCard], part: str) -> None:
    """Scroll to ``part``'s card and put the focus on its first usable control (or on it)."""
    card = cards.get(part)
    if card is None:
        return
    area: QWidget | None = card.parentWidget()
    while area is not None and not isinstance(area, QScrollArea):
        area = area.parentWidget()
    if area is not None:
        area.ensureWidgetVisible(card)
    buttons = (card.mode_button, card.more_button)
    usable = [button for button in buttons if button.isVisible() and button.isEnabled()]
    (usable[0] if usable else card).setFocus(Qt.FocusReason.OtherFocusReason)
