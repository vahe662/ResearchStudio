from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QObject,
    QSortFilterProxyModel,
    QTimer,
    Qt,
    Signal,
)
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    
    QHeaderView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QFileDialog,
)

from ui.instrumentation import Instrumentation
from ui.pages.base_page import BasePage


class ShopsTableModel(QAbstractTableModel):
    """
    Model-backed representation of the Shops table.

    Important:
    - Stores Python dictionaries, not QTableWidgetItems.
    - Provides display, sorting, tooltip, foreground, alignment,
      and Etsy URL data through Qt roles.
    - No Qt widgets are created during worker-side preparation.
    """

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

    DISPLAY_ROLE = Qt.DisplayRole
    SORT_ROLE = Qt.UserRole
    URL_ROLE = Qt.UserRole + 1

    TREND_COLORS = {
        "up": QColor(0, 150, 0),
        "down": QColor(200, 0, 0),
        "stable": QColor(110, 110, 110),
        "unknown": QColor(130, 130, 130),
        "insufficient_data": QColor(130, 130, 130),
    }

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._rows: list[dict[str, Any]] = []

    # ---------------------------------------------------------
    # Basic model
    # ---------------------------------------------------------

    def rowCount(
        self,
        parent: QModelIndex = QModelIndex(),
    ) -> int:
        if parent.isValid():
            return 0

        return len(self._rows)

    def columnCount(
        self,
        parent: QModelIndex = QModelIndex(),
    ) -> int:
        if parent.isValid():
            return 0

        return len(self.HEADERS)

    def headerData(
        self,
        section: int,
        orientation: Qt.Orientation,
        role: int = Qt.DisplayRole,
    ):
        if role != Qt.DisplayRole:
            return None

        if orientation == Qt.Horizontal:
            if 0 <= section < len(self.HEADERS):
                return self.HEADERS[section]

        return str(section + 1)

    # ---------------------------------------------------------
    # Data roles
    # ---------------------------------------------------------

    def data(
        self,
        index: QModelIndex,
        role: int = Qt.DisplayRole,
    ):
        if not index.isValid():
            return None

        row = index.row()
        column = index.column()

        if row < 0 or row >= len(self._rows):
            return None

        result = self._rows[row]

        # -----------------------------------------------------
        # Display text
        # -----------------------------------------------------

        if role == Qt.DisplayRole:
            return result["display"][column]

        # -----------------------------------------------------
        # Sorting
        # -----------------------------------------------------

        if role == self.SORT_ROLE:
            return result["sort"][column]

        # -----------------------------------------------------
        # Etsy URL
        # -----------------------------------------------------

        if role == self.URL_ROLE:
            if column == 1:
                return result.get("shop_url")

            return None

        # -----------------------------------------------------
        # Tooltips
        # -----------------------------------------------------

        if role == Qt.ToolTipRole:
            if column == 0:
                return result["trend_tooltip"]

            if column == 1:
                return result["shop_tooltip"]

            return None

        # -----------------------------------------------------
        # Trend foreground color
        # -----------------------------------------------------

        if role == Qt.ForegroundRole:
            if column in (0, 6):
                return self.TREND_COLORS.get(
                    result["direction"],
                    self.TREND_COLORS["unknown"],
                )

            return None

        # -----------------------------------------------------
        # Alignment
        # -----------------------------------------------------

        if role == Qt.TextAlignmentRole:
            if column == 0:
                return (
                    Qt.AlignCenter
                    | Qt.AlignVCenter
                )

            if column in (
                2,
                3,
                4,
                5,
                6,
                7,
                8,
            ):
                return (
                    Qt.AlignRight
                    | Qt.AlignVCenter
                )

            return (
                Qt.AlignLeft
                | Qt.AlignVCenter
            )

        return None

    # ---------------------------------------------------------
    # Row replacement
    # ---------------------------------------------------------

    def set_rows(
        self,
        rows: list[dict[str, Any]],
    ):
        self.beginResetModel()

        self._rows = list(rows)

        self.endResetModel()

    def clear(self):
        self.beginResetModel()

        self._rows = []

        self.endResetModel()

    def row_data(self, source_row: int) -> dict[str, Any] | None:
        if (
            0 <= source_row < len(self._rows)
        ):
            return self._rows[source_row]

        return None


class ShopsProxyModel(QSortFilterProxyModel):
    """
    Provides case-insensitive filtering across all nine columns and
    numeric-aware sorting.
    """

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)

        self.setFilterCaseSensitivity(
            Qt.CaseInsensitive
        )

        # Shop names returned by the SQLite research search.
        # None means no research filter is active.
        self._research_shop_names: set[str] | None = None

    def set_research_shop_names(
        self,
        shop_names: set[str] | None,
    ):
        if shop_names is None:
            self._research_shop_names = None
        else:
            self._research_shop_names = {
                str(name).strip().casefold()
                for name in shop_names
                if str(name).strip()
            }

        self.invalidateFilter()

    def filterAcceptsRow(
        self,
        source_row: int,
        source_parent: QModelIndex,
    ) -> bool:
        model = self.sourceModel()

        if model is None:
            return False

        # -----------------------------------------------------
        # Research filter:
        # SQLite has already searched shop name, title,
        # description, category, materials, and ingredients.
        # -----------------------------------------------------

        if self._research_shop_names is not None:
            shop_index = model.index(
                source_row,
                1,
                source_parent,
            )

            shop_name = model.data(
                shop_index,
                Qt.DisplayRole,
            )

            if (
                shop_name is None
                or str(shop_name).strip().casefold()
                not in self._research_shop_names
            ):
                return False

        return True

    def lessThan(
        self,
        left: QModelIndex,
        right: QModelIndex,
    ) -> bool:
        model = self.sourceModel()

        if model is None:
            return super().lessThan(
                left,
                right,
            )

        left_value = model.data(
            left,
            ShopsTableModel.SORT_ROLE,
        )

        right_value = model.data(
            right,
            ShopsTableModel.SORT_ROLE,
        )

        # Numeric values
        if isinstance(
            left_value,
            (int, float),
        ) and isinstance(
            right_value,
            (int, float),
        ):
            return left_value < right_value

        # Fallback to normalized text
        return str(
            left_value if left_value is not None else ""
        ).casefold() < str(
            right_value if right_value is not None else ""
        ).casefold()


class ShopsTableView(QTableView):
    """
    Shops-specific table view.

    Keeps the useful EnhancedTable behaviors without modifying the
    shared EnhancedTable class.
    """

    open_etsy_requested = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.setAlternatingRowColors(True)

        self.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.setSelectionMode(
            QAbstractItemView.SingleSelection
        )

        # Do not let Qt automatically sort during initial model load.
        # Header clicks are handled explicitly below.
        self.setSortingEnabled(False)

        self.setContextMenuPolicy(
            Qt.CustomContextMenu
        )

        self.customContextMenuRequested.connect(
            self._show_context_menu
        )

        self.doubleClicked.connect(
            self._open_selected_etsy
        )

        header = self.horizontalHeader()

        header.setSortIndicatorShown(True)
        header.setSortIndicator(
            1,
            Qt.AscendingOrder,
        )

        header.sectionClicked.connect(
            self._handle_header_click
        )

        header.setSectionResizeMode(
            0,
            QHeaderView.Fixed,
        )

        header.setSectionResizeMode(
            1,
            QHeaderView.Stretch,
        )

        for column in range(2, 9):
            header.setSectionResizeMode(
                column,
                QHeaderView.Interactive,
            )

        self.setColumnWidth(0, 70)
        self.setColumnWidth(2, 90)
        self.setColumnWidth(3, 110)
        self.setColumnWidth(4, 90)
        self.setColumnWidth(5, 110)
        self.setColumnWidth(6, 110)
        self.setColumnWidth(7, 110)
        self.setColumnWidth(8, 110)

    # ---------------------------------------------------------
    # Manual header sorting
    # ---------------------------------------------------------

    def _handle_header_click(
        self,
        column: int,
    ):
        header = self.horizontalHeader()

        current_column = (
            header.sortIndicatorSection()
        )

        current_order = (
            header.sortIndicatorOrder()
        )

        if current_column == column:
            if current_order == Qt.AscendingOrder:
                order = Qt.DescendingOrder
            else:
                order = Qt.AscendingOrder
        else:
            order = Qt.AscendingOrder

        header.setSortIndicator(
            column,
            order,
        )

        model = self.model()

        if model is None:
            return

        model.sort(
            column,
            order,
        )

    # ---------------------------------------------------------
    # URL extraction
    # ---------------------------------------------------------

    def _url_from_index(
        self,
        index: QModelIndex,
    ) -> str | None:
        if not index.isValid():
            return None

        proxy = self.model()

        if proxy is None:
            return None

        url = proxy.data(
            index,
            ShopsTableModel.URL_ROLE,
        )

        if isinstance(url, str):
            if url.startswith("http"):
                return url

        row = index.row()

        shop_index = proxy.index(
            row,
            1,
        )

        url = proxy.data(
            shop_index,
            ShopsTableModel.URL_ROLE,
        )

        if isinstance(url, str):
            if url.startswith("http"):
                return url

        return None

    # ---------------------------------------------------------
    # Double-click Etsy
    # ---------------------------------------------------------

    def _open_selected_etsy(
        self,
        index: QModelIndex,
    ):
        url = self._url_from_index(index)

        if url:
            self.open_etsy_requested.emit(
                url
            )

    # ---------------------------------------------------------
    # Context menu
    # ---------------------------------------------------------

    def _show_context_menu(self, position):
        index = self.indexAt(position)

        menu = QMenu(self)

        copy_action = QAction(
            "Copy Selected",
            self,
        )

        copy_action.triggered.connect(
            self.copy_selected
        )

        menu.addAction(
            copy_action
        )

        if index.isValid():
            url = self._url_from_index(
                index
            )

            if url:
                open_action = QAction(
                    "Open Etsy",
                    self,
                )

                open_action.triggered.connect(
                    lambda: self.open_etsy_requested.emit(
                        url
                    )
                )

                menu.addAction(
                    open_action
                )

        export_action = QAction(
            "Export Selected to CSV",
            self,
        )

        export_action.triggered.connect(
            self.export_selected
        )

        menu.addAction(
            export_action
        )

        menu.exec(
            self.viewport().mapToGlobal(
                position
            )
        )

    # ---------------------------------------------------------
    # Copy
    # ---------------------------------------------------------

    def _selected_source_rows(self) -> list[int]:
        selection = self.selectionModel()

        if selection is None:
            return []

        rows = selection.selectedRows()

        proxy_model = self.model()

        if proxy_model is None:
            return []

        source_rows = []

        for proxy_index in rows:
            source_index = (
                proxy_model.mapToSource(
                    proxy_index
                )
            )

            if source_index.isValid():
                source_rows.append(
                    source_index.row()
                )

        return sorted(
            set(source_rows)
        )

    def copy_selected(self):
        selection = self.selectionModel()

        if selection is None:
            return

        indexes = selection.selectedIndexes()

        if not indexes:
            return

        proxy_model = self.model()

        if proxy_model is None:
            return

        rows = sorted(
            set(
                index.row()
                for index in indexes
            )
        )

        columns = sorted(
            set(
                index.column()
                for index in indexes
            )
        )

        output = []

        for row in rows:
            values = []

            for column in columns:
                index = proxy_model.index(
                    row,
                    column,
                )

                value = proxy_model.data(
                    index,
                    Qt.DisplayRole,
                )

                values.append(
                    str(
                        value
                        if value is not None
                        else ""
                    )
                )

            output.append(
                "\t".join(values)
            )

        from PySide6.QtGui import QGuiApplication

        QGuiApplication.clipboard().setText(
            "\n".join(output)
        )

    # ---------------------------------------------------------
    # Export CSV
    # ---------------------------------------------------------

    def export_selected(self):
        selection = self.selectionModel()

        if selection is None:
            return

        indexes = selection.selectedIndexes()

        if not indexes:
            return

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Export Selection",
            "shops_export.csv",
            "CSV Files (*.csv)",
        )

        if not path:
            return

        proxy_model = self.model()

        if proxy_model is None:
            return

        rows = sorted(
            set(
                index.row()
                for index in indexes
            )
        )

        columns = sorted(
            set(
                index.column()
                for index in indexes
            )
        )

        try:
            with open(
                path,
                "w",
                newline="",
                encoding="utf-8",
            ) as handle:
                writer = csv.writer(handle)

                writer.writerow(
                    [
                        proxy_model.headerData(
                            column,
                            Qt.Horizontal,
                            Qt.DisplayRole,
                        )
                        for column in columns
                    ]
                )

                for row in rows:
                    writer.writerow(
                        [
                            proxy_model.data(
                                proxy_model.index(
                                    row,
                                    column,
                                ),
                                Qt.DisplayRole,
                            )
                            for column in columns
                        ]
                    )

        except OSError as exc:
            print(
                f"Failed to export shops CSV: {exc}"
            )


class ShopsPage(BasePage):

    HEADERS = ShopsTableModel.HEADERS

    # Kept for compatibility with the existing page logic.
    TREND_COLORS = {
        "up": (
            QColor(0, 150, 0),
            QColor(0, 110, 0),
        ),
        "down": (
            QColor(200, 0, 0),
            QColor(160, 0, 0),
        ),
        "stable": (
            QColor(110, 110, 110),
            QColor(90, 90, 90),
        ),
        "insufficient_data": (
            QColor(130, 130, 130),
            QColor(120, 120, 120),
        ),
    }

    def __init__(
        self,
        repository,
    ):
        super().__init__()

        self.repository = repository

        self._filter_generation = 0

        self._filter_timer = QTimer(self)
        self._filter_timer.setSingleShot(True)
        self._filter_timer.setInterval(300)

        self._filter_timer.timeout.connect(
            self._run_research_filter
        )

        self.model = ShopsTableModel(
            self
        )

        self.proxy_model = ShopsProxyModel(
            self
        )

        self.proxy_model.setSourceModel(
            self.model
        )

        # Do not let the proxy continuously re-sort/re-filter
        # while a large model is being replaced.
        self.proxy_model.setDynamicSortFilter(
            False
        )

        layout = QVBoxLayout(self)

        from ui.widgets.base_widgets import add_help_to_layout

        add_help_to_layout(
            layout,
            "shops",
            "Shops",
        )

        # -----------------------------------------------------
        # Controls
        # -----------------------------------------------------

        controls = QHBoxLayout()

        self.filter_box = QLineEdit()

        self.filter_box.setPlaceholderText(
            "Filter shops..."
        )

        self.refresh_button = QPushButton(
            "Refresh"
        )

        controls.addWidget(
            self.filter_box
        )

        controls.addWidget(
            self.refresh_button
        )

        layout.addLayout(
            controls
        )

        # -----------------------------------------------------
        # Table
        # -----------------------------------------------------

        self.table = ShopsTableView()

        self.table.setModel(
            self.proxy_model
        )



        # A large model should use a uniform row height.
        # resizeRowsToContents() over thousands of rows blocks the
        # Qt GUI thread for seconds.
        self.table.verticalHeader().setDefaultSectionSize(28)
        self.table.verticalHeader().setMinimumSectionSize(28)
        self.table.verticalHeader().setSectionResizeMode(
            QHeaderView.Fixed
        )

        layout.addWidget(
            self.table
        )

        # -----------------------------------------------------
        # Details
        # -----------------------------------------------------

        self.details = QLabel(
            "Select a shop to see its top listings, "
            "ingredients, and keywords."
        )

        self.details.setWordWrap(
            True
        )

        layout.addWidget(
            self.details
        )

        # -----------------------------------------------------
        # Status
        # -----------------------------------------------------

        self.status = QLabel(
            "Ready"
        )

        layout.addWidget(
            self.status
        )

        # -----------------------------------------------------
        # Signals
        # -----------------------------------------------------

        self.refresh_button.clicked.connect(
            self.refresh
        )

        self.filter_box.textChanged.connect(
            self._queue_research_filter
        )

        self.table.selectionModel().selectionChanged.connect(
            self.show_details
        )

        self.table.open_etsy_requested.connect(
            self._open_etsy_url
        )

    # =========================================================
    # Formatting
    # =========================================================

    @staticmethod
    def _money(
        value,
    ):
        if value is None:
            return "—"

        return f"${value:.2f}"

    @staticmethod
    def _rating(
        value,
    ):
        if value is None:
            return "—"

        return f"{value:.2f}"

    @staticmethod
    def _trend_text(
        signals,
    ):
        direction = signals.get(
            "direction",
            "insufficient_data",
        )

        p30 = (
            signals.get(
                "periods",
                {},
            ).get(
                30,
                {},
            )
        )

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
                change_text = (
                    f"+{change:,}"
                )
            else:
                change_text = (
                    f"{change:,}"
                )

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
    def _trend_tooltip(
        direction,
        change_text,
    ):
        if direction == "up":
            return (
                "Improving: "
                f"{change_text} reviews "
                "in approximately 30 days"
            )

        if direction == "down":
            return (
                "Declining: "
                f"{change_text} reviews "
                "in approximately 30 days"
            )

        if direction == "stable":
            return (
                "Stable: "
                f"{change_text} reviews "
                "in approximately 30 days"
            )

        return (
            "Not enough shop-history data yet."
        )

    @staticmethod
    def _trend_colors(
        direction,
    ):
        return ShopsPage.TREND_COLORS.get(
            direction,
            ShopsPage.TREND_COLORS[
                "insufficient_data"
            ],
        )

    # =========================================================
    # Worker-side preparation
    # =========================================================

    def _prepare_shop_rows(
        self,
    ):
        """
        All SQLite access and pure-Python formatting happen here.

        No Qt model/view objects are created in this worker.
        """

        results = (
            self.repository.get_all_shop_signals(
                "",
                None,
            )
        )

        prepared = []

        for result in results:
            shop = result["shop"]
            tracked = result["tracked"]
            signals = result["signals"]

            shop_name = str(
                shop["shop_name"] or ""
            ).strip()

            arrow, change_text, direction = (
                self._trend_text(
                    signals
                )
            )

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
            else:
                review_change = 0
                change_display = "—"

            if shop_name:
                safe_shop = (
                    shop_name
                    .strip()
                    .replace(
                        " ",
                        "-",
                    )
                )

                shop_url = (
                    "https://www.etsy.com/shop/"
                    f"{safe_shop}"
                )
            else:
                shop_url = None

            if tracked:
                shop_tooltip = (
                    "Tracked shop\n"
                    f"Shop ID: {tracked['shop_id']}\n"
                    f"Shop reviews: "
                    f"{tracked['review_count']:,}\n"
                    f"Status: "
                    f"{tracked['status']}"
                )
            else:
                shop_tooltip = (
                    "Shop-history data has not "
                    "been collected yet."
                )

            prepared.append(
                {
                    "shop": shop,
                    "tracked": tracked,
                    "signals": signals,

                    "shop_name": shop_name,
                    "arrow": arrow,
                    "direction": direction,

                    "change_text": change_text,
                    "change_display": change_display,
                    "review_change": review_change,

                    "trend_tooltip": (
                        self._trend_tooltip(
                            direction,
                            change_text,
                        )
                    ),

                    "shop_tooltip": shop_tooltip,

                    "shop_url": shop_url,

                    "display": [
                        arrow,
                        shop_name,
                        str(
                            shop["product_count"]
                        ),
                        self._money(
                            shop[
                                "average_price"
                            ]
                        ),
                        self._rating(
                            shop[
                                "average_rating"
                            ]
                        ),
                        f"{shop['total_reviews']:,}",
                        change_display,
                        self._money(
                            shop[
                                "lowest_price"
                            ]
                        ),
                        self._money(
                            shop[
                                "highest_price"
                            ]
                        ),
                    ],

                    "sort": [
                        review_change,
                        shop_name.casefold(),
                        shop["product_count"]
                        if shop[
                            "product_count"
                        ] is not None
                        else -1,
                        shop["average_price"]
                        if shop[
                            "average_price"
                        ] is not None
                        else -1,
                        shop["average_rating"]
                        if shop[
                            "average_rating"
                        ] is not None
                        else -1,
                        shop["total_reviews"]
                        if shop[
                            "total_reviews"
                        ] is not None
                        else -1,
                        review_change,
                        shop["lowest_price"]
                        if shop[
                            "lowest_price"
                        ] is not None
                        else -1,
                        shop["highest_price"]
                        if shop[
                            "highest_price"
                        ] is not None
                        else -1,
                    ],
                }
            )

        prepared.sort(
            key=lambda row: row["shop_name"].casefold()
        )

        return prepared

    # =========================================================
    # Filtering
    # =========================================================

    def _queue_research_filter(
        self,
        text: str,
    ):
        self._filter_generation += 1
        generation = self._filter_generation

        self._filter_timer.stop()

        if not text.strip():
            self.proxy_model.set_research_shop_names(
                None
            )

            total = self.model.rowCount()

            self.status.setText(
                f"{total:,} shops"
            )

            return

        self.status.setText(
            "Searching shops..."
        )

        self._filter_timer.start()

    def _run_research_filter(
        self,
    ):
        text = self.filter_box.text().strip()
        generation = self._filter_generation

        if not text:
            self.proxy_model.set_research_shop_names(
                None
            )
            return

        self.worker_manager.submit(
            self.repository.search_shop_names,
            text,
            name="shops_research_filter",
            owner=self,
            generation=self.generation,
            callback=lambda matches: (
                self._on_research_filter_results(
                    matches,
                    text,
                    generation,
                )
            ),
        )

    def _on_research_filter_results(
        self,
        matches,
        text: str,
        filter_generation: int,
    ):
        # Ignore stale results if the user typed something newer.
        if filter_generation != self._filter_generation:
            return

        current_text = (
            self.filter_box.text().strip()
        )

        if current_text != text:
            return

        self.proxy_model.set_research_shop_names(
            matches
        )

        visible = self.proxy_model.rowCount()
        total = self.model.rowCount()

        self.status.setText(
            f"{visible:,} of {total:,} shops shown"
        )

        self.logger.info(
            "Shop research filter: %r -> %d matches",
            text,
            len(matches),
        )

    # =========================================================
    # Refresh
    # =========================================================

    @Instrumentation.trace
    def refresh(
        self,
    ):
        super().refresh()

        self.status.setText(
            "Loading shops..."
        )

        self.worker_manager.submit(
            self._prepare_shop_rows,
            name="shops_load",
            owner=self,
            generation=self.generation,
            callback=self._on_shops_loaded,
        )

    # =========================================================
    # Populate model
    # =========================================================

    @Instrumentation.trace
    def _on_shops_loaded(
        self,
        results,
    ):
        import time

        self.logger.info(
            "Entering _on_shops_loaded"
        )

        if not isinstance(
            results,
            list,
        ):
            self.logger.error(
                "Unexpected Shops result type: %s",
                type(results).__name__,
            )
            return

        # -----------------------------------------------------
        # Freeze proxy work during the large model replacement.
        # -----------------------------------------------------

        self.table.setSortingEnabled(
            False
        )

        set_model_start = time.time()

        self.model.set_rows(
            results
        )

        set_model_ms = (
            time.time() - set_model_start
        ) * 1000

        # The initial filter is normally empty, so there is
        # nothing to invalidate here. The model reset already
        # informs the proxy about the new source data.
        #
        # Only invalidate when an actual filter is active.
        filter_text = (
            self.filter_box.text().strip()
        )

        invalidate_ms = 0.0

        if filter_text:
            invalidate_start = time.time()

            self.proxy_model.invalidateFilter()

            invalidate_ms = (
                time.time() - invalidate_start
            ) * 1000

        # Sorting is restored after the model is populated.
        # Initial alphabetical order is prepared in the worker.
        tracked_count = sum(
            1
            for result in results
            if result["tracked"] is not None
        )

        rising_count = sum(
            1
            for result in results
            if result["direction"] == "up"
        )

        falling_count = sum(
            1
            for result in results
            if result["direction"] == "down"
        )

        self.status.setText(
            f"{len(results):,} shops | "
            f"{tracked_count:,} tracked | "
            f"? {rising_count:,} rising | "
            f"? {falling_count:,} declining"
        )

        self.logger.info(
            "Shops model timing: "
            "set_model=%.2f ms | "
            "invalidate=%.2f ms | "
            "initial_sort=worker",
            set_model_ms,
            invalidate_ms,
        )

        # Interactive sorting is handled by header clicks.
        # Do not enable Qt automatic sorting here because doing so
        # would immediately sort all rows during startup.

        self.logger.info(
            "Finished _on_shops_loaded"
        )

    # =========================================================
    # Etsy URL
    # =========================================================

    def _open_etsy_url(
        self,
        url: str,
    ):
        if not url:
            return

        from ui.widgets.base_widgets import (
            open_etsy_url,
        )

        open_etsy_url(
            url=url
        )

    # =========================================================
    # Shop details
    # =========================================================

    @Instrumentation.trace
    def show_details(
        self,
        selected=None,
        deselected=None,
    ):
        selection_model = (
            self.table.selectionModel()
        )

        if selection_model is None:
            return

        selected_rows = (
            selection_model.selectedRows()
        )

        if not selected_rows:
            return

        proxy_index = selected_rows[0]

        source_index = (
            self.proxy_model.mapToSource(
                proxy_index
            )
        )

        result = self.model.row_data(
            source_index.row()
        )

        if result is None:
            return

        shop_name = result[
            "shop_name"
        ]

        if not shop_name:
            return

        self.worker_manager.submit(
            self.repository.get_details,
            shop_name,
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
                for row
                in detail["listings"][:3]
            )
            or "No listings"
        )

        self.details.setText(
            f"Top ingredients: {ingredients}\n"
            f"Top keywords: {keywords}\n"
            f"Best performing listings: {best}"
        )