from PySide6.QtGui import QPixmap
import requests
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

        self.image = QLabel()
        self.image.setFixedSize(200, 200)
        self.image.setScaledContents(True)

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

    def display_product(self, product):

        self.title.setText(f"Title: {product.title}")
        self.price.setText(f"Price: ${product.price:.2f}")
        self.shop.setText(f"Shop: {product.shop}")
        self.rating.setText(f"Rating: {product.rating}")
        self.reviews.setText(f"Reviews: {product.review_count}")
        self.listing_id.setText(f"Listing ID: {product.listing_id}")
        if getattr(product, "image_url", ""):

            try:

                response = requests.get(product.image_url, timeout=10)

                pixmap = QPixmap()
                pixmap.loadFromData(response.content)

                self.image.setPixmap(pixmap)

            except Exception as e:

                print("Image Error:", e)