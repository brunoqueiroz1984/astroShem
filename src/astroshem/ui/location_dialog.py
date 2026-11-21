from PyQt6.QtWidgets import (
    QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QWidget,
)

from ..astrology.models import Location
from ..places import Place
from .city_search import CitySearch


class LocationFields:
    def __init__(self, location: Location, form: QFormLayout, *, name_label: str = "Name") -> None:
        self.name = QLineEdit(location.name)
        self.name.setObjectName("locationName")
        self._latitude = self._coordinates(-90, 90, location.latitude)
        self._longitude = self._coordinates(-180, 180, location.longitude)
        self.time_zone = QLineEdit(location.time_zone)
        self.time_zone.setObjectName("locationTimeZone")
        self.time_zone.setPlaceholderText("e.g. Europe/Berlin")
        city_search = CitySearch()
        city_search.place_selected.connect(self._select_place)
        form.addRow("Search &city", city_search)
        form.addRow(name_label, self.name)
        form.addRow("Latitude (° north)", self._latitude)
        form.addRow("Longitude (° east)", self._longitude)
        form.addRow("IANA time zone", self.time_zone)

    def _select_place(self, place: Place) -> None:
        self.name.setText(place.label)
        self._latitude.setValue(place.latitude)
        self._longitude.setValue(place.longitude)
        self.time_zone.setText(place.time_zone)

    @staticmethod
    def _coordinates(minimum: int, maximum: int, value: float) -> QDoubleSpinBox:
        field = QDoubleSpinBox()
        field.setRange(minimum, maximum)
        field.setDecimals(6)
        field.setValue(value)
        return field

    def location(self) -> Location:
        return Location(
            self.name.text().strip(), self._latitude.value(), self._longitude.value(), self.time_zone.text().strip()
        )


class LocationDialog(QDialog):
    def __init__(self, location: Location, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle("Chart location")
        self.setMinimumWidth(370)
        self.selected_location: Location | None = None
        self._error = QLabel()
        self._error.setObjectName("errorLabel")
        self._error.setWordWrap(True)
        self._error.hide()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        apply_button = buttons.addButton("Apply", QDialogButtonBox.ButtonRole.AcceptRole)
        apply_button.setDefault(True)
        buttons.accepted.connect(self._apply)
        buttons.rejected.connect(self.reject)

        layout = QFormLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        self._fields = LocationFields(location, layout)
        layout.addRow(self._error)
        layout.addRow(buttons)
        self._fields.name.setFocus()
        self._fields.name.selectAll()

    def _apply(self) -> None:
        try:
            self.selected_location = self._fields.location()
        except ValueError as error:
            self._error.setText(str(error))
            self._error.show()
            return
        self.accept()
