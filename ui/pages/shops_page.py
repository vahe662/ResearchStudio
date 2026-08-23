from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QSplitter,
    QTableWidgetItem,
    QVBoxLayout,
)

from ui.instrumentation import Instrumentation
from ui.pages.base_page import BasePage
from ui.widgets.base_widgets import (
    EnhancedTable,
    TableFilterWidget,
    add_help_to_layout,
)


class NumericTableItem(QTableWidgetItem):
    def __init__(self, text, value):
        super().__init__(text)

        self.setData(
            Qt.UserRole,
            value if value is not None else -1,
        )

    def __lt__(self, other):
        return (
            self.data(Qt.UserRole)
            < other.data(Qt.UserRole)
        )


class ShopsPage(BasePage):
    HEADERS = [
        "Trend",
        "Shop Name",
        "Products",
        "Average Price",
        "Rating",
        "Reviews",
        "30d Change",
        "Lowest Price",
        "Highest Price",
    ]

    def __init__(self, repository):
        super().__init__()

        self.repository = repository

        layout = QVBoxLayout(self)

        add_help_to_layout(
            layout,
            "shops",
            "Shops",
        )

        # ---------------------------------------------------------
        # Controls
        # ---------------------------------------------------------

        controls = QHBoxLayout()

        self.table = EnhancedTable(
            0,
            len(self.HEADERS),
        )

        self.table.setHorizontalHeaderLabels(
            self.HEADERS
        )

        self.table.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SingleSelection
        )

        header = self.table.horizontalHeader()

        header.setSectionResizeMode(
            0,
            QHeaderView.Fixed,
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.Stretch,
        )

        for column in range(2, len(self.HEADERS)):
            header.setSectionResizeMode(
                column,
                QHeaderView.Interactive,
            )

        self.table.setColumnWidth(0, 70)
        self.table.setColumnWidth(2, 90)
        self.table.setColumnWidth(3, 110)
        self.table.setColumnWidth(4, 90)
        self.table.setColumnWidth(5, 110)
        self.table.setColumnWidth(6, 110)
        self.table.setColumnWidth(7, 110)
        self.table.setColumnWidth(8, 110)

        self.filter_widget = TableFilterWidget(
            self.table
        )

        self.refresh_button = QPushButton(
            "Refresh"
        )

        controls.addWidget(
            self.filter_widget
        )

        controls.addWidget(
            self.refresh_button
        )

        layout.addLayout(controls)

        # ---------------------------------------------------------
        # Table
        # ---------------------------------------------------------

        layout.addWidget(self.table)

        # ---------------------------------------------------------
        # Details
        # ---------------------------------------------------------

        self.details = QLabel(
            "Select a shop to see its top listings, "
            "ingredients, and keywords."
        )

        self.details.setWordWrap(True)

        layout.addWidget(self.details)

        # ---------------------------------------------------------
        # Status
        # ---------------------------------------------------------

        self.status = QLabel(
            "Ready"
        )

        layout.addWidget(self.status)

        self.refresh_button.clicked.connect(
            self.refresh
        )

        self.table.itemSelectionChanged.connect(
            self.show_details
        )

    # =========================================================
    # Formatting
    # =========================================================

    @staticmethod
    def _money(value):
        if value is None:
            return "—"

        return f"${value:.2f}"

    @staticmethod
    def _rating(value):
        if value is None:
            return "—"

        return f"{value:.2f}"

    @staticmethod
    def _trend_text(signals):
        direction = signals.get(
            "direction",
            "insufficient_data",
        )

        p30 = signals.get(
            "periods",
            {},
        ).get(30, {})

        if direction == "up":
            change = p30.get(
                "review_change",
                0,
            )

            return (
                "↑",
                f"+{change:,}",
                "up",
            )

        if direction == "down":
            change = p30.get(
                "review_change",
                0,
            )

            return (
                "↓",
                f"{change:,}",
                "down",
            )

        if direction == "stable":
            change = p30.get(
                "review_change",
                0,
            )

            if change > 0:
                change_text = f"+{change:,}"
            else:
                change_text = f"{change:,}"

            return (
                "→",
                change_text,
                "stable",
            )

        return (
            "?",
            "No history",
            "unknown",
        )

    @staticmethod
    def _trend_colors(direction):
        if direction == "up":
            return (
                QColor(0, 150, 0),
                QColor(0, 110, 0),
            )

        if direction == "down":
            return (
                QColor(200, 0, 0),
                QColor(160, 0, 0),
            )

        if direction == "stable":
            return (
                QColor(110, 110, 110),
                QColor(90, 90, 90),
            )

        return (
            QColor(130, 130, 130),
            QColor(120, 120, 120),
        )

    # =========================================================
    # Refresh
    # =========================================================

    def refresh(self):
        super().refresh()

        self.status.setText(
            "Loading shops..."
        )

        self.worker_manager.submit(
            self.repository.get_all_shop_signals,
            "",
            None,
            name="shops_load",
            owner=self,
            generation=self.generation,
            callback=self._on_shops_loaded,
        )

    # =========================================================
    # Populate table
    # =========================================================

    @Instrumentation.trace
    def _on_shops_loaded(self, results):

        self.logger.info(
            "Entering _on_shops_loaded"
        )

        if not self.table:
            self.logger.warning(
                "Table is invalid, skipping"
            )
            return

        import time

        total_start = time.time()

        try:
            Instrumentation.mark_ui_update_start(
                self,
                "ShopsTable",
            )

            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)

            header = self.table.horizontalHeader()

            header.setSectionResizeMode(
                0,
                QHeaderView.Fixed,
            )

            header.setSectionResizeMode(
                1,
                QHeaderView.Stretch,
            )

            self.table.setSortingEnabled(False)

            row_count_start = time.time()

            self.table.setRowCount(
                len(results)
            )

            row_count_duration = (
                time.time() - row_count_start
            ) * 1000

            set_item_start = time.time()

            for row_index, result in enumerate(results):

                shop = result["shop"]
                signals = result["signals"]
                tracked = result["tracked"]

                shop_name = (
                    shop["shop_name"]
                    or ""
                )

                # -------------------------------------------------
                # Trend
                # -------------------------------------------------

                arrow, change_text, direction = (
                    self._trend_text(signals)
                )

                trend_item = QTableWidgetItem(
                    arrow
                )

                trend_item.setTextAlignment(
                    Qt.AlignCenter
                )

                arrow_color, _ = (
                    self._trend_colors(
                        direction
                    )
                )

                trend_item.setForeground(
                    arrow_color
                )

                trend_item.setData(
                    Qt.UserRole,
                    (
                        signals.get("periods", {})
                        .get(30, {})
                        .get("review_change", 0)
                    ),
                )

                # Tooltip gives the user the actual evidence.
                if direction == "up":
                    trend_item.setToolTip(
                        f"Improving: {change_text} "
                        f"reviews in approximately 30 days"
                    )

                elif direction == "down":
                    trend_item.setToolTip(
                        f"Declining: {change_text} "
                        f"reviews in approximately 30 days"
                    )

                elif direction == "stable":
                    trend_item.setToolTip(
                        f"Stable: {change_text} "
                        f"reviews in approximately 30 days"
                    )

                else:
                    trend_item.setToolTip(
                        "Not enough shop-history data yet."
                    )

                # -------------------------------------------------
                # Shop name
                # -------------------------------------------------

                shop_item = QTableWidgetItem(
                    shop_name
                )

                # Preserve the old behavior for now.
                # We will later replace this guessed URL with
                # the actual shop_url from the shops table.
                if shop_name:
                    safe_shop = (
                        str(shop_name)
                        .strip()
                        .replace(" ", "-")
                    )

                    shop_item.setData(
                        Qt.UserRole,
                        (
                            "https://www.etsy.com/shop/"
                            f"{safe_shop}"
                        ),
                    )

                # -------------------------------------------------
                # 30-day review change
                # -------------------------------------------------

                p30 = (
                    signals.get(
                        "periods",
                        {},
                    ).get(
                        30,
                        {},
                    )
                )

                if p30.get("available"):
                    review_change = p30.get(
                        "review_change",
                        0,
                    )

                    if review_change > 0:
                        change_display = (
                            f"+{review_change:,}"
                        )
                    else:
                        change_display = (
                            f"{review_change:,}"
                        )

                    change_item = NumericTableItem(
                        change_display,
                        review_change,
                    )

                    change_color, _ = (
                        self._trend_colors(
                            direction
                        )
                    )

                    change_item.setForeground(
                        change_color
                    )

                else:
                    change_item = NumericTableItem(
                        "—",
                        0,
                    )

                # -------------------------------------------------
                # Existing columns
                # -------------------------------------------------

                values = [
                    trend_item,
                    shop_item,
                    NumericTableItem(
                        str(
                            shop["product_count"]
                        ),
                        shop["product_count"],
                    ),
                    NumericTableItem(
                        self._money(
                            shop["average_price"]
                        ),
                        shop["average_price"],
                    ),
                    NumericTableItem(
                        self._rating(
                            shop["average_rating"]
                        ),
                        shop["average_rating"],
                    ),
                    NumericTableItem(
                        f"{shop['total_reviews']:,}",
                        shop["total_reviews"],
                    ),
                    change_item,
                    NumericTableItem(
                        self._money(
                            shop["lowest_price"]
                        ),
                        shop["lowest_price"],
                    ),
                    NumericTableItem(
                        self._money(
                            shop["highest_price"]
                        ),
                        shop["highest_price"],
                    ),
                ]

                # -------------------------------------------------
                # If tracked, show useful tooltip on shop name
                # -------------------------------------------------

                if tracked:
                    shop_item.setToolTip(
                        "Tracked shop\n"
                        f"Shop ID: {tracked['shop_id']}\n"
                        f"Shop reviews: "
                        f"{tracked['review_count']:,}\n"
                        f"Status: {tracked['status']}"
                    )
                else:
                    shop_item.setToolTip(
                        "Shop-history data has not "
                        "been collected yet."
                    )

                for column, item in enumerate(
                    values
                ):
                    self.table.setItem(
                        row_index,
                        column,
                        item,
                    )

            set_item_duration = (
                time.time() - set_item_start
            ) * 1000

            header.setSectionResizeMode(
                0,
                QHeaderView.Fixed,
            )

            header.setSectionResizeMode(
                1,
                QHeaderView.Stretch,
            )

            self.table.setSortingEnabled(
                True
            )

            self.table.setUpdatesEnabled(
                True
            )

            self.table.blockSignals(
                False
            )

            total_duration = (
                time.time() - total_start
            ) * 1000

            Instrumentation.instrument_population(
                "ShopsTable",
                len(results),
                len(self.HEADERS),
                row_count_duration,
                set_item_duration,
                0,
                total_duration,
            )

            tracked_count = sum(
                1
                for result in results
                if result["tracked"] is not None
            )

            rising_count = sum(
                1
                for result in results
                if result["signals"].get(
                    "direction"
                ) == "up"
            )

            falling_count = sum(
                1
                for result in results
                if result["signals"].get(
                    "direction"
                ) == "down"
            )

            self.status.setText(
                f"{len(results):,} shops shown | "
                f"{tracked_count:,} tracked | "
                f"↑ {rising_count:,} rising | "
                f"↓ {falling_count:,} declining"
            )

            self.logger.info(
                "Finished _on_shops_loaded"
            )

        finally:
            Instrumentation.mark_ui_update_end()

            self.table.setUpdatesEnabled(
                True
            )

            self.table.blockSignals(
                False
            )

    # =========================================================
    # Shop details
    # =========================================================

    @Instrumentation.trace
    def show_details(self):

        item = self.table.item(
            self.table.currentRow(),
            1,
        )

        if item is None:
            return

        self.worker_manager.submit(
            self.repository.get_details,
            item.text(),
            name="shop_details",
            owner=self,
            generation=self.generation,
            callback=self._on_details_loaded,
        )

    @Instrumentation.trace
    def _on_details_loaded(
        self,
        detail,
    ):
        ingredients = (
            ", ".join(
                name
                for name, _
                in detail["ingredients"]
            )
            or "No ingredient data"
        )

        keywords = (
            ", ".join(
                name
                for name, _
                in detail["keywords"]
            )
            or "No keyword data"
        )

        best = (
            ", ".join(
                row["title"]
                for row in detail["listings"][:3]
            )
            or "No listings"
        )

        self.details.setText(
            f"Top ingredients: {ingredients}\n"
            f"Top keywords: {keywords}\n"
            f"Best performing listings: {best}"
        )