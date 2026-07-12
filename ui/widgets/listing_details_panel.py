from PySide6.QtWidgets import (
    QWidget,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class ListingDetailsPanel(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout()

        layout.addWidget(QLabel("<h2>Listing Details</h2>"))

        self.image = QLabel("Image")
        self.title = QLabel("Title:")
        self.price = QLabel("Price:")
        self.shop = QLabel("Shop:")
        self.rating = QLabel("Rating:")
        self.reviews = QLabel("Reviews:")
        self.listing_id = QLabel("Listing ID:")

        self.open_button = QPushButton("Open Etsy")

        layout.addWidget(self.image)
        layout.addWidget(self.title)
        layout.addWidget(self.price)
        layout.addWidget(self.shop)
        layout.addWidget(self.rating)
        layout.addWidget(self.reviews)
        layout.addWidget(self.listing_id)

        layout.addStretch()

        layout.addWidget(self.open_button)

        self.setLayout(layout)