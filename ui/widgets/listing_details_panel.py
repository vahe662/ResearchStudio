import requests
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ui.instrumentation import Instrumentation
from ui.workers.worker_manager import WorkerManager


class ListingDetailsPanel(QWidget):
    _image_cache = {}

    def __init__(self, repository):
        super().__init__()
        self.repository = repository
        self.worker_manager = WorkerManager.instance()
        self.current_image_url = None
        self.generation = 0
        self._active = True # Default to true as it's part of a page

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

    @Instrumentation.trace
    def display_product(self, product):
        self.generation += 1
        self.title.setText(f"Title: {product.title}")
        if product.price_min and product.price_max and product.price_min != product.price_max:
            self.price.setText(
                f"Price: ${product.price_min:.2f} – ${product.price_max:.2f}"
            )
        else:
            self.price.setText(f"Price: ${product.price:.2f}")
        self.shop.setText(f"Shop: {product.shop}")
        self.rating.setText(f"Rating: {product.rating}")
        self.reviews.setText(f"Reviews: {product.review_count}")
        self.listing_id.setText(f"Listing ID: {product.listing_id}")
        
        url = getattr(product, "image_url", "")
        if url:
            self.image.setText("Loading image...")
            self.worker_manager.submit(
                self._load_image, url,
                name=f"img_{product.listing_id}",
                owner=self,
                generation=self.generation,
                callback=self._on_image_loaded
            )
        else:
            self.image.clear()
            self.image.setText("No image")

    def _load_image(self, url):
        if url in self._image_cache:
            Instrumentation.record_cache_hit("image")
            return self._image_cache[url]
            
        Instrumentation.record_cache_miss("image")
        try:
            response = requests.get(url, timeout=10)
            if response.status_code == 200:
                self._image_cache[url] = response.content
                # Update memory usage (approximate)
                Instrumentation.cache_stats["image"]["memory"] += len(response.content)
                return response.content
            return None
        except Exception:
            return None

    @Instrumentation.trace
    def _on_image_loaded(self, data):
        if not self.image: return
        if data:
            try:
                pixmap = QPixmap()
                pixmap.loadFromData(data)
                self.image.setPixmap(pixmap)
            except Exception:
                self.image.setText("Image Error")
        else:
            self.image.setText("No Image Data")

    def clear(self):
        self.title.setText("Title:")
        self.price.setText("Price:")
        self.shop.setText("Shop:")
        self.rating.setText("Rating:")
        self.reviews.setText("Reviews:")
        self.listing_id.setText("Listing ID:")
        self.image.clear()
        self.image.setText("No selection")
