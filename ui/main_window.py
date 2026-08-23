import logging
import time

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import (
    QAction,
    QDesktopServices,
    QKeySequence,
    QShortcut,
    QUndoStack,
)
from PySide6.QtWidgets import (
    QApplication,
    QDockWidget,
    QFileDialog,
    QLabel,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from analysis.market_analyzer import MarketAnalyzer
from context.ai_context_builder import AIContextBuilder
from controllers.search_controller import SearchController
from database.database import DATABASE
from database.ingredient_repository import IngredientRepository
from database.project_repository import ProjectRepository
from database.shop_repository import ShopRepository
from database.supplier_repository import SupplierRepository
from performance_tracker import TRACKER
from services.ai.assistant_service import AssistantService
from services.ai.provider_factory import AIProviderFactory
from services.analytics_service import AnalyticsService
from services.etsy_service import EtsyService
from services.report_service import ReportService
from services.settings_service import SettingsService
from ui.commands import BlacklistCommand
from ui.instrumentation import Instrumentation
from ui.pages.analytics_page import AnalyticsPage
from ui.pages.dashboard_page import DashboardPage
from ui.pages.etsy_search_page import EtsySearchPage
from ui.pages.ingredient_learning_window import IngredientLearningWindow
from ui.pages.ingredients_page import IngredientsPage
from ui.pages.listings_page import ListingsPage
from ui.pages.projects_page import ProjectsPage
from ui.pages.settings_page import SettingsPage
from ui.pages.shops_page import ShopsPage
from ui.pages.suppliers_page import SuppliersPage
from ui.widgets.ai_assistant_dock import AIAssistantDock
from ui.widgets.developer_diagnostics_dock import DeveloperDiagnosticsDock
from ui.widgets.developer_toolbar import DeveloperToolbar
from ui.widgets.formula_compare_dock import FormulaCompareDock
from ui.widgets.ingredient_explorer_dock import IngredientExplorerDock
from ui.widgets.market_intelligence_dock import MarketIntelligenceDock
from ui.widgets.navigation_panel import NavigationPanel
from ui.widgets.opportunity_engine_dock import OpportunityEngineDock
from ui.widgets.scraper_monitor_dock import ScraperMonitorDock
from ui.workers.worker_manager import WorkerManager


class MainWindow(QMainWindow):
    searchProgress = Signal(int, int, object)
    rebuildProgress = Signal(int, int)

    def __init__(self):
        super().__init__()

        self.service = EtsyService()
        self.analytics_service = AnalyticsService(self.service.repository)
        self.report_service = ReportService(self.service.repository)
        self.settings_service = SettingsService()
        self.shop_repository = ShopRepository(DATABASE)
        self.ingredient_repository = IngredientRepository()
        self.supplier_repository = SupplierRepository()
        self.project_repository = ProjectRepository(DATABASE)
        
        from services.opportunity_service import OpportunityService
        self.opportunity_service = OpportunityService(self.service.repository)
        self.market_analyzer = MarketAnalyzer(self.service.repository)
        self.ai_provider = AIProviderFactory.create(self.settings_service)
        self.ai_context_service = AIContextBuilder(
            self.service.repository, self.shop_repository, self.ingredient_repository,
            self.supplier_repository, self.settings_service, self.ai_provider
        )
        self.assistant_service = AssistantService(self.ai_provider, self.ai_context_service)
        self.worker_manager = WorkerManager.instance()
        
        # Developer Mode Initialization
        if self.settings_service.get_developer_mode():
            Instrumentation.DEVELOPER_MODE = True
        
        from ui.instrumentation import SIGNALS as INSTR_SIGNALS
        INSTR_SIGNALS.error_occurred.connect(self._on_instrumentation_error)
        
        self.loader_thread = None
        self.loader = None
        self.search_controller = SearchController(self)
        self.undo_stack = QUndoStack(self)
        
        self.searchProgress.connect(self._update_search_progress)
        self.rebuildProgress.connect(self._update_rebuild_progress_ui)
        
        self.dock_actions = {}

        self.help_shortcut = QShortcut(QKeySequence("F1"), self)
        self.help_shortcut.activated.connect(self.show_context_help)

        self.setWindowTitle(" Research Studio ")
        
        logger = logging.getLogger("main")
        
        dash_start = time.perf_counter()
        self.dashboard_page = DashboardPage(self.analytics_service)
        self.dashboard_page.help_key = "dashboard"
        logger.info(f"Dashboard ({ (time.perf_counter() - dash_start) * 1000:.2f} ms)")
        
        research_start = time.perf_counter()
        self.etsy_page = EtsySearchPage(self.service.repository)
        self.etsy_page.help_key = "etsy_search"
        self.etsy_page.pages.setValue(self.settings_service.get_search_pages())
        logger.info(f"Research ({ (time.perf_counter() - research_start) * 1000:.2f} ms)")

        # Lazy loaded pages
        self.listings_page = None
        self.shops_page = None
        self.ingredients_page = None
        self.analytics_page = None
        self.projects_page = None
        self.suppliers_page = None
        self.settings_page = None

        self.ai_dock = None
        self.diag_dock = None
        self.dev_toolbar = None
        self.market_intel_dock = None
        self.ingredient_explorer_dock = None
        self.formula_compare_dock = None
        self.opportunity_engine_dock = None
        self.scraper_monitor_dock = None

        self.keyword = self.etsy_page.keyword
        self.pages = self.etsy_page.pages
        self.start_button = self.etsy_page.search_button
        self.start_button.clicked.connect(self.start_scraping)
        self.keyword.returnPressed.connect(self.start_scraping)
        self.table = self.etsy_page.table
        self.table.blacklistRequested.connect(self.add_blacklist_rule)
        self.details = self.etsy_page.details
        # ===========================
        # Menu Bar
        # ===========================

        menu = self.menuBar()

        file_menu = menu.addMenu("File")
        edit_menu = menu.addMenu("Edit")
        view_menu = menu.addMenu("View")
        search_menu = menu.addMenu("Search")
        database_menu = menu.addMenu("Database")
        reports_menu = menu.addMenu("Reports")
        tools_menu = menu.addMenu("Tools")
        repair_action = tools_menu.addAction("Repair Incomplete Listings")
        repair_action.triggered.connect(self.run_repair_tool)
        help_menu = menu.addMenu("Help")

        exit_action = file_menu.addAction("Exit")
        exit_action.triggered.connect(self.close)
        
        support_package_action = file_menu.addAction("Generate Support Package")
        support_package_action.triggered.connect(self.generate_support_package)
        undo_action = self.undo_stack.createUndoAction(self, "Undo")
        undo_action.setShortcut("Ctrl+Z")
        redo_action = self.undo_stack.createRedoAction(self, "Redo")
        redo_action.setShortcut("Ctrl+Y")
        edit_menu.addAction(undo_action); edit_menu.addAction(redo_action)

        market_intel_action = view_menu.addAction("Market Intelligence")
        market_intel_action.setCheckable(True)
        market_intel_action.setChecked(False)
        market_intel_action.triggered.connect(lambda checked: self.toggle_dock("market_intel", checked))
        self.dock_actions["market_intel"] = market_intel_action

        ingredient_explorer_action = view_menu.addAction("Ingredient Explorer")
        ingredient_explorer_action.setCheckable(True)
        ingredient_explorer_action.setChecked(False)
        ingredient_explorer_action.triggered.connect(lambda checked: self.toggle_dock("ingredient_explorer", checked))
        self.dock_actions["ingredient_explorer"] = ingredient_explorer_action

        formula_compare_action = view_menu.addAction("Formula Compare")
        formula_compare_action.setCheckable(True)
        formula_compare_action.setChecked(False)
        formula_compare_action.triggered.connect(lambda checked: self.toggle_dock("formula_compare", checked))
        self.dock_actions["formula_compare"] = formula_compare_action

        opportunity_engine_action = view_menu.addAction("Opportunity Engine")
        opportunity_engine_action.setCheckable(True)
        opportunity_engine_action.setChecked(False)
        opportunity_engine_action.triggered.connect(lambda checked: self.toggle_dock("opportunity_engine", checked))
        self.dock_actions["opportunity_engine"] = opportunity_engine_action

        scraper_monitor_action = view_menu.addAction("Scraper Monitor")
        scraper_monitor_action.setCheckable(True)
        scraper_monitor_action.setChecked(False)
        scraper_monitor_action.triggered.connect(lambda checked: self.toggle_dock("scraper_monitor", checked))
        self.dock_actions["scraper_monitor"] = scraper_monitor_action

        ai_dock_action = view_menu.addAction("AI Assistant")
        ai_dock_action.setCheckable(True)
        ai_dock_action.setChecked(False)
        ai_dock_action.triggered.connect(lambda checked: self.toggle_dock("ai_assistant", checked))
        self.dock_actions["ai_assistant"] = ai_dock_action

        diag_dock_action = view_menu.addAction("Developer Diagnostics")
        diag_dock_action.setCheckable(True)
        diag_dock_action.setChecked(False)
        diag_dock_action.triggered.connect(lambda checked: self.toggle_dock("diagnostics", checked))
        self.dock_actions["diagnostics"] = diag_dock_action
        
        dev_tools_action = view_menu.addAction("Developer Tools")
        dev_tools_action.setCheckable(True)
        dev_tools_action.setChecked(Instrumentation.DEVELOPER_MODE)
        dev_tools_action.triggered.connect(self.toggle_developer_mode)

        new_search_action = search_menu.addAction("New Etsy Search")
        new_search_action.triggered.connect(lambda: self.change_page("research"))
        new_search_action.setShortcut("Ctrl+F")
        self.recent_searches_menu = search_menu.addMenu("Recent Searches")
        self.recent_searches_menu.aboutToShow.connect(self.populate_recent_searches)
        refresh_database_action = database_menu.addAction("Refresh Saved Data")
        refresh_database_action.triggered.connect(self.refresh_saved_data)
        rebuild_index_action = database_menu.addAction("Rebuild Ingredient Index")
        rebuild_index_action.triggered.connect(self.rebuild_ingredient_index)
        for label, extension, exporter in (
            ("Export Listings as CSV", "csv", self.report_service.export_csv),
            ("Export Listings as Excel", "xlsx", self.report_service.export_excel),
            ("Export Listings as PDF", "pdf", self.report_service.export_pdf),
        ):
            action = reports_menu.addAction(label)
            action.triggered.connect(lambda checked=False, ext=extension, func=exporter: self.export_report(ext, func))
        learning_action = tools_menu.addAction("Ingredient Learning Queue")
        learning_action.triggered.connect(self.open_ingredient_learning)
        ai_action = tools_menu.addAction("Toggle AI Assistant")
        ai_action.triggered.connect(lambda: self.toggle_dock("ai_assistant", not (self.ai_dock and self.ai_dock.isVisible())))
        
        diag_action = tools_menu.addAction("Toggle Developer Diagnostics")
        diag_action.triggered.connect(lambda: self.toggle_dock("diagnostics", not (self.diag_dock and self.diag_dock.isVisible())))

        intel_action = tools_menu.addAction("Toggle Market Intelligence")
        intel_action.triggered.connect(lambda: self.toggle_dock("market_intel", not (self.market_intel_dock and self.market_intel_dock.isVisible())))
        
        explorer_action = tools_menu.addAction("Toggle Ingredient Explorer")
        explorer_action.triggered.connect(lambda: self.toggle_dock("ingredient_explorer", not (self.ingredient_explorer_dock and self.ingredient_explorer_dock.isVisible())))
        
        compare_action = tools_menu.addAction("Toggle Formula Compare")
        compare_action.triggered.connect(lambda: self.toggle_dock("formula_compare", not (self.formula_compare_dock and self.formula_compare_dock.isVisible())))
        
        opportunity_action = tools_menu.addAction("Toggle Opportunity Engine")
        opportunity_action.triggered.connect(lambda: self.toggle_dock("opportunity_engine", not (self.opportunity_engine_dock and self.opportunity_engine_dock.isVisible())))
        
        monitor_action = tools_menu.addAction("Toggle Scraper Monitor")
        monitor_action.triggered.connect(lambda: self.toggle_dock("scraper_monitor", not (self.scraper_monitor_dock and self.scraper_monitor_dock.isVisible())))
        
        about_action = help_menu.addAction("About Research Studio")
        about_action.triggered.connect(self.show_about)

        self.setMinimumSize(1400, 900)
        central = QWidget()
        self.setCentralWidget(central)



        # ===========================
        # Status Bar
        # ===========================

        self.statusBar().showMessage(
            "Ready | Database: Unknown | Provider: Offline"

        )
        # Progress Bar
        self.progress = QProgressBar()
        self.progress.setMinimum(0)
        self.progress.setMaximum(100)
        self.progress.setValue(0)
        self.progress.setFixedWidth(180)
        self.progress.setStyleSheet("""
        QProgressBar {
            border: 1px solid gray;
            border-radius: 4px;
            text-align: center;
        }

        QProgressBar::chunk {
            background-color: #2ecc71;
        }
        """)

        self.db_status = QLabel("Database: Connected")
        self.db_status.setStyleSheet("padding-right: 10px; color: #7f8c8d;")
        self.ai_status = QLabel("AI: Offline")
        self.ai_status.setStyleSheet("padding-right: 10px; color: #7f8c8d;")
        
        self.health_score_btn = QPushButton("Health: --%")
        self.health_score_btn.setFlat(True)
        self.health_score_btn.setStyleSheet("color: green; font-weight: bold; border: none; padding: 0px 5px;")
        self.health_score_btn.clicked.connect(lambda: self.toggle_dock("diagnostics", True))
        self.health_score_btn.setVisible(Instrumentation.DEVELOPER_MODE)

        self.statusBar().addPermanentWidget(self.db_status)
        self.statusBar().addPermanentWidget(self.ai_status)
        self.statusBar().addPermanentWidget(self.health_score_btn)
        self.statusBar().addPermanentWidget(self.progress)

        # ===========================
        # Toolbar
        # ===========================

        toolbar = QToolBar("Main Toolbar")
        self.addToolBar(toolbar)
        
        # Developer Toolbar
        self.dev_toolbar = DeveloperToolbar(self)
        self.addToolBar(self.dev_toolbar)
        self.dev_toolbar.setVisible(Instrumentation.DEVELOPER_MODE)

        search_action = QAction("Search", self)
        search_action.triggered.connect(lambda: self.change_page("research"))
        toolbar.addAction(search_action)

        export_action = QAction("Export", self)
        export_action.triggered.connect(lambda: self.export_report("csv", self.report_service.export_csv))
        toolbar.addAction(export_action)

        reports_action = QAction("Reports", self)
        reports_action.triggered.connect(lambda: self.change_page("analytics"))
        toolbar.addAction(reports_action)

        # ----------------------------
        # Keyword
        # ------------------------

        self.navigation = NavigationPanel()
        self.stack = QStackedWidget()
        self.stack.addWidget(self.dashboard_page)
        self.stack.addWidget(self.etsy_page)
        
        # Other pages will be added to stack when initialized
        
        initial_page = "research" if self.settings_service.get_open_research_on_startup() else "dashboard"
        self.change_page(initial_page)

        # Initialize all docks so restoreState() works correctly
        for name in list(self.dock_actions.keys()):
            dock = self._get_dock(name)
            if dock:
                self._on_dock_visibility_changed(name, dock.isVisible())

        geometry = self.settings_service.get_geometry()
        state = self.settings_service.get_window_state()
        
        if geometry:
            self.restoreGeometry(geometry)
        else:
            self.showMaximized()
            
        if state:
            self.restoreState(state)
            
        self.apply_theme(self.settings_service.get_dark_mode())

        splitter = QSplitter()
        splitter.addWidget(self.navigation)
        splitter.addWidget(self.stack)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)

        layout = QVBoxLayout(central)
        layout.addWidget(splitter)

        self.navigation.pageRequested.connect(self.change_page)


        # ----------------------------
        # Layout
        # ----------------------------
    def loading_finished(self):
        self.table.viewport().update()
        self.table.viewport().repaint()
        self.table.repaint()

        self.statusBar().showMessage("Ready")
    def open_listing(self, row, column):
        item = self.table.item(row, 5)
        if item is None:
            return

        listing_id = item.text()
        url = f"https://www.etsy.com/listing/{listing_id}"

        # Fetch details in background if not already running
        task_name = f"details_{listing_id}"
        if not self.worker_manager.is_running(task_name):
            self.worker_manager.submit(self.service.get_listing_details, url, name=task_name)

        # Open Etsy immediately
        QDesktopServices.openUrl(QUrl(url))

    def update_listing(self, row, details, stats, generation=None):
        if not self.etsy_page or not self.table:
            return

        # Reject stale callbacks BEFORE touching the debug tracker.
        if (
                generation is not None
                and hasattr(self.etsy_page, "generation")
                and self.etsy_page.generation != generation
        ):
            return

        from ui.debug.debug_manager import DebugManager

        tracker = DebugManager.instance().listings()

        target_id = (
            str(details.get("listing_id"))
            if details and "listing_id" in details
            else None
        )

        # INSTRUMENTATION
        import threading

        print(
            f"[TIMELINE] {target_id} | "
            f"Thread: {threading.current_thread().name} | "
            f"Gen: {generation} | "
            f"TS: {time.time()} | "
            f"ACTION: MainWindow.update_listing ENTERED"
        )

        start_update = None

        if target_id:
            TRACKER.record_timestamp(
                target_id,
                "ResultsTable update START"
            )
            TRACKER.increment_count("ui_row_updates")
            start_update = time.time()
            tracker.ui_update_started(target_id)

        try:
            # -------------------------------------------------------------
            # Verify listing identity
            # -------------------------------------------------------------
            listing = None

            if target_id:
                if (
                        0 <= row < len(self.products)
                        and str(self.products[row].listing_id) == target_id
                ):
                    listing = self.products[row]
                else:
                    listing = self._product_map.get(target_id)

                    if listing:
                        row = self._product_row_map.get(
                            target_id,
                            row
                        )

            elif 0 <= row < len(self.products):
                listing = self.products[row]

            if not listing:
                logging.warning(
                    "update_listing(): LISTING NOT FOUND | "
                    "row=%s | listing_id=%s | total=%s",
                    row,
                    target_id,
                    len(self.products),
                )
                return

            # -------------------------------------------------------------
            # Update progress
            # -------------------------------------------------------------
            total = len(self.products)

            if total > 0:
                val = 50 + int(((row + 1) / total) * 50)
                self.progress.setValue(min(100, val))

            # -------------------------------------------------------------
            # Update status bar
            # -------------------------------------------------------------
            msg = (
                f"Discovery: {stats['rendered']} Rendered, "
                f"{stats['shadow']} Shadow | "
                f"Queue: {stats['queued']} Queued, "
                f"{stats['downloaded']} Downloaded | "
                f"Results: {stats['succeeded']} Succeeded, "
                f"{stats['failed']} Failed | "
                f"Coverage: {stats['coverage']:.1f}%"
            )

            self.statusBar().showMessage(msg)

            # -------------------------------------------------------------
            # Update Listing object
            # -------------------------------------------------------------
            if details:
                for key, value in details.items():
                    if hasattr(listing, key):
                        setattr(listing, key, value)
            else:
                if not listing.title.startswith("[Failed"):
                    listing.title = (
                        f"[Failed to load details] "
                        f"{listing.title}"
                    )

            # -------------------------------------------------------------
            # Refresh table
            # -------------------------------------------------------------
            if target_id:
                TRACKER.record_timestamp(
                    target_id,
                    "listingUpdated signal"
                )

            print(
                f"[TIMELINE] {target_id} | "
                f"Thread: {threading.current_thread().name} | "
                f"Gen: {generation} | "
                f"TS: {time.time()} | "
                f"ACTION: Emitting listingUpdated "
                f"(via update_row) | "
                f"Who: MainWindow.update_listing"
            )

            self.table.source_model.update_row(row)

            # -------------------------------------------------------------
            # Refresh details panel if selected
            # -------------------------------------------------------------
            current_index = self.table.currentIndex()

            if current_index.isValid():
                source_index = self.table.proxy_model.mapToSource(
                    current_index
                )

                if source_index.row() == row:
                    self.details.display_product(listing)

        except Exception as e:
            logging.error(
                f"Error in update_listing: {e}",
                exc_info=True
            )

        finally:
            if target_id and start_update is not None:
                TRACKER.record_duration(
                    target_id,
                    "ResultsTable update",
                    time.time() - start_update
                )

                TRACKER.record_timestamp(
                    target_id,
                    "ResultsTable update END"
                )

                TRACKER.record_timestamp(
                    target_id,
                    "Completed"
                )

                tracker.ui_update_finished(target_id)

    def _find_research_table_row(self, listing_id):
        listing_id_str = str(listing_id)
        for i, p in enumerate(self.products):
            if str(p.listing_id) == listing_id_str:
                return i
        return None

    @Instrumentation.trace
    def refresh_saved_data(self):
        # INSTRUMENTATION
        import threading
        print(f"[TIMELINE] Global | Thread: {threading.current_thread().name} | Gen: N/A | TS: {time.time()} | ACTION: MainWindow.refresh_saved_data (Initiates table reloads)")
        
        self.progress.setValue(0)
        self.statusBar().showMessage("Ready", 5000)
        Instrumentation.update_pipeline("Populate UI", "Completed")
        if self.listings_page: self.listings_page.refresh()
        if self.dashboard_page: self.dashboard_page.refresh()
        if self.shops_page: self.shops_page.refresh()
        if self.analytics_page: self.analytics_page.refresh()
        if self.suppliers_page: self.suppliers_page.refresh()
        if self.ai_dock: self.ai_dock.refresh()
        if self.ingredient_explorer_dock: self.ingredient_explorer_dock.refresh()
        if self.formula_compare_dock: self.formula_compare_dock.refresh()
        if self.opportunity_engine_dock: self.opportunity_engine_dock.refresh()
        if self.diag_dock: self.diag_dock.refresh()
        if self.market_intel_dock: self.market_intel_dock.refresh()

    def add_blacklist_rule(self, rule_type, value):
        self.undo_stack.push(BlacklistCommand(self.service.blacklist_repository, rule_type, value))
        self.statusBar().showMessage(f"Blacklisted {rule_type}: {value}", 5000)
        self.settings_page.refresh_blacklist()

        # Filter the current product list and update the model
        self.products = [
            p for p in self.products 
            if self.service.filter.accept(p.title, p.shop, p.category, p.listing_id)
        ]
        self.table.source_model.set_listings(self.products)

    def populate_recent_searches(self):
        self.recent_searches_menu.clear()
        searches = self.settings_service.get_recent_searches()
        if not searches:
            action = self.recent_searches_menu.addAction("No recent searches")
            action.setEnabled(False)
            return
        for query in searches:
            action = self.recent_searches_menu.addAction(query)
            action.triggered.connect(lambda checked=False, value=query: self.open_recent_search(value))

    def open_recent_search(self, query):
        self.change_page("research")
        self.keyword.setText(query)
        self.start_scraping()

    def export_report(self, extension, exporter):
        path, _ = QFileDialog.getSaveFileName(self, "Export Listings", f"listings.{extension}", f"*.{extension}")
        if not path:
            return
        try:
            exporter(path)
            self.statusBar().showMessage(f"Report exported: {path}", 5000)
        except Exception as error:
            QMessageBox.critical(self, "Export Failed", str(error))

    def rebuild_ingredient_index(self):
        """Triggers the background rebuilding of the ingredient search index."""
        if self.worker_manager.is_running("rebuild_index"):
            return

        reply = QMessageBox.question(
            self, "Rebuild Index",
            "This will re-process every listing description to extract cosmetic ingredients.\n"
            "Existing extracted data will be cleared and recreated. Continue?",
            QMessageBox.Yes | QMessageBox.No
        )
        
        if reply == QMessageBox.No:
            return
            
        self.progress.setValue(0)
        self.statusBar().showMessage("Rebuilding Ingredient Index...")
        
        def update_progress(current, total):
            self.rebuildProgress.emit(current, total)
            
        # Move to worker to avoid freezing UI
        self.worker_manager.submit(
            self.service.repository.rebuild_ingredients_index, 
            update_progress,
            name="rebuild_index",
            callback=self._on_rebuild_finished,
            error_callback=self._on_rebuild_error
        )

    def _on_rebuild_finished(self, stats):
        try:
            # Re-check if we are still alive (MainWindow usually is, but good practice)
            _ = self.windowTitle()
        except RuntimeError:
            logging.info("SKIP STALE CALLBACK: _on_rebuild_finished")
            return

        from PySide6.QtCore import QTimer
        QMessageBox.information(
            self, "Rebuild Complete",
            f"Ingredient index rebuilt successfully.\n\n"
            f"Processed: {stats['processed']} listings\n"
            f"Recognized: {stats['recognized']} ingredients\n"
            f"Unknown: {stats['unknown']}\n"
            f"Skipped: {stats['skipped']}"
        )
        self.statusBar().showMessage("Index Rebuild Complete", 5000)
        self.progress.setValue(0)
        
        # Refresh UI pages that depend on this data via a timer to avoid deadlock in WorkerManager
        if self.ingredients_page: QTimer.singleShot(0, self.ingredients_page.refresh)
        if self.analytics_page: QTimer.singleShot(0, self.analytics_page.refresh)

    def _on_rebuild_error(self, message):
        QMessageBox.critical(self, "Error", f"Failed to rebuild index: {message}")
        self.statusBar().showMessage("Rebuild Failed", 5000)
        self.progress.setValue(0)

    def _update_rebuild_progress_ui(self, current, total):
        self.progress.setMaximum(total)
        self.progress.setValue(current)

    def open_ingredient_learning(self):
        self.learning_window = IngredientLearningWindow()
        self.learning_window.show()

    def show_about(self):
        QMessageBox.about(self, "About Research Studio", "Research Studio\nMarket intelligence and product development for handmade businesses.")

    def show_context_help(self):
        """Shows help for the currently focused dock or active page."""
        from ui.widgets.help_dialog import HelpDialog
        
        # 1. Check if a dock widget has focus
        focused = QApplication.focusWidget()
        while focused:
            if isinstance(focused, QDockWidget) and hasattr(focused, 'help_key') and focused.help_key:
                HelpDialog.show_help(focused.help_key, self)
                return
            focused = focused.parentWidget()
            
        # 2. Check all visible docks to see if one of their children has focus
        for dock in self.findChildren(QDockWidget):
            if dock.isVisible() and dock.hasFocus():
                 if hasattr(dock, 'help_key') and dock.help_key:
                    HelpDialog.show_help(dock.help_key, self)
                    return

        # 3. If no focused dock, use the current page in the stack
        current_page = self.stack.currentWidget()
        if hasattr(current_page, 'help_key') and current_page.help_key:
            HelpDialog.show_help(current_page.help_key, self)

    def refresh_ai_provider(self):
        self.ai_provider = AIProviderFactory.create(self.settings_service)
        self.assistant_service = AssistantService(self.ai_provider, self.ai_context_service)
        # Update the context builder's internal analyzer with the new provider
        self.ai_context_service.system_analyzer.ai_provider = self.ai_provider
        
        status = "Online" if self.ai_provider.name != "Mock" else "Mock Mode"
        self.ai_status.setText(f"AI: {status} ({self.ai_provider.name})")

        if self.ai_dock:
            self.ai_dock.assistant_service = self.assistant_service
            self.ai_dock.provider_label.setText(f"Provider: {self.ai_provider.name}")

    def apply_theme(self, dark_mode):
        if dark_mode:
            self.setStyleSheet("""
                QMainWindow, QWidget { background: #20252b; color: #e6edf3; }
                QLineEdit, QTextEdit, QTableWidget, QComboBox { background: #2a3038; color: #e6edf3; border: 1px solid #46515d; }
                QHeaderView::section { background: #303842; color: #e6edf3; padding: 6px; border: 0; }
                QPushButton { background: #364d61; color: #ffffff; padding: 6px 10px; border-radius: 3px; }
                QPushButton:hover { background: #46739a; }
                QTableWidget { alternate-background-color: #29333e; gridline-color: #3c4652; }
            """)
        else:
            self.setStyleSheet("")

    def closeEvent(self, event):
        self.settings_service.save_window_state(self.saveGeometry(), self.saveState())
        super().closeEvent(event)
    def toggle_developer_mode(self, enabled):
        Instrumentation.DEVELOPER_MODE = enabled
        self.settings_service.set_developer_mode(enabled)
        if self.settings_page:
            self.settings_page.developer_mode.setChecked(enabled)
        
        if self.dev_toolbar:
            self.dev_toolbar.setVisible(enabled)
        
        if self.health_score_btn:
            self.health_score_btn.setVisible(enabled)
        
        if not enabled:
            # Hide diagnostics if disabled
            if self.diag_dock and self.diag_dock.isVisible():
                self.toggle_dock("diagnostics", False)
        
        self.statusBar().showMessage(f"Developer Mode {'Enabled' if enabled else 'Disabled'}", 3000)

    def generate_support_package(self):
        from ui.utils import generate_support_zip
        path, _ = QFileDialog.getSaveFileName(self, "Save Support Package", "diagnostic_report.zip", "*.zip")
        if not path: return
        
        try:
            generate_support_zip(path, self)
            QMessageBox.information(self, "Success", f"Support package saved to {path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to generate support package: {e}")

    def _on_instrumentation_error(self, error_data):
        # Auto-capture on major failures
        critical_causes = ["Fatal", "Database Corruption", "Stale Callback", "Timeout"]
        if error_data.get("cause") in critical_causes or "corruption" in error_data.get("exception", "").lower():
            self.statusBar().showMessage("CRITICAL ERROR DETECTED: Generating diagnostic report...")
            try:

                from ui.utils import generate_support_zip
                filename = f"diagnostic_report_{int(time.time())}.zip"
                generate_support_zip(filename, self)
                self.statusBar().showMessage(f"Diagnostic report saved: {filename}", 10000)
            except Exception as e:
                logging.error(f"Auto-capture failed: {e}")

    def toggle_dock(self, name, visible):
        dock = self._get_dock(name)
        if dock:
            if dock.isVisible() == visible:
                return
            dock.setVisible(visible)
            # on_enter/on_leave are handled by visibilityChanged signal connection
            # which calls _on_dock_visibility_changed

    def _get_dock(self, name):
        if name == "ai_assistant":
            if not self.ai_dock:
                self.ai_dock = AIAssistantDock(self.assistant_service, self)
                self.ai_dock.visibilityChanged.connect(self.dock_actions["ai_assistant"].setChecked)
                self.ai_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("ai_assistant", visible))
                self.addDockWidget(Qt.RightDockWidgetArea, self.ai_dock)
                if self.diag_dock:
                    self.ai_dock.worker_completed.connect(self.diag_dock.refresh)
            return self.ai_dock
        elif name == "diagnostics":
            if not self.diag_dock:
                self.diag_dock = DeveloperDiagnosticsDock(self, self.ai_context_service, self)
                self.diag_dock.visibilityChanged.connect(self.dock_actions["diagnostics"].setChecked)
                self.diag_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("diagnostics", visible))
                self.addDockWidget(Qt.RightDockWidgetArea, self.diag_dock)
                if self.ai_dock:
                    self.ai_dock.worker_completed.connect(self.diag_dock.refresh)
            return self.diag_dock
        elif name == "market_intel":
            if not self.market_intel_dock:
                self.market_intel_dock = MarketIntelligenceDock(self.service.repository, self)
                self.market_intel_dock.visibilityChanged.connect(self.dock_actions["market_intel"].setChecked)
                self.market_intel_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("market_intel", visible))
                self.addDockWidget(Qt.LeftDockWidgetArea, self.market_intel_dock)
            return self.market_intel_dock
        elif name == "ingredient_explorer":
            if not self.ingredient_explorer_dock:
                self.ingredient_explorer_dock = IngredientExplorerDock(self.service.repository, self)
                self.ingredient_explorer_dock.visibilityChanged.connect(self.dock_actions["ingredient_explorer"].setChecked)
                self.ingredient_explorer_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("ingredient_explorer", visible))
                self.addDockWidget(Qt.BottomDockWidgetArea, self.ingredient_explorer_dock)
            return self.ingredient_explorer_dock
        elif name == "formula_compare":
            if not self.formula_compare_dock:
                self.formula_compare_dock = FormulaCompareDock(self.service.repository, self.service.repository.extractor, self)
                self.formula_compare_dock.visibilityChanged.connect(self.dock_actions["formula_compare"].setChecked)
                self.formula_compare_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("formula_compare", visible))
                self.addDockWidget(Qt.RightDockWidgetArea, self.formula_compare_dock)
            return self.formula_compare_dock
        elif name == "opportunity_engine":
            if not self.opportunity_engine_dock:
                self.opportunity_engine_dock = OpportunityEngineDock(self.opportunity_service, self)
                self.opportunity_engine_dock.visibilityChanged.connect(self.dock_actions["opportunity_engine"].setChecked)
                self.opportunity_engine_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("opportunity_engine", visible))
                self.addDockWidget(Qt.RightDockWidgetArea, self.opportunity_engine_dock)
            return self.opportunity_engine_dock
        elif name == "scraper_monitor":
            if not self.scraper_monitor_dock:
                self.scraper_monitor_dock = ScraperMonitorDock(self)
                self.scraper_monitor_dock.visibilityChanged.connect(self.dock_actions["scraper_monitor"].setChecked)
                self.scraper_monitor_dock.visibilityChanged.connect(lambda visible: self._on_dock_visibility_changed("scraper_monitor", visible))
                self.addDockWidget(Qt.BottomDockWidgetArea, self.scraper_monitor_dock)
            return self.scraper_monitor_dock
        return None

    def _on_dock_visibility_changed(self, name, visible):
        dock = getattr(self, self._get_dock_attr(name), None)
        if dock:
            if visible:
                if hasattr(dock, "on_enter"):
                    dock.on_enter()
            else:
                if hasattr(dock, "on_leave"):
                    dock.on_leave()

    def _get_dock_attr(self, name):
        mapping = {
            "ai_assistant": "ai_dock",
            "diagnostics": "diag_dock",
            "market_intel": "market_intel_dock",
            "ingredient_explorer": "ingredient_explorer_dock",
            "formula_compare": "formula_compare_dock",
            "opportunity_engine": "opportunity_engine_dock",
            "scraper_monitor": "scraper_monitor_dock"
        }
        return mapping.get(name)

    @Instrumentation.trace
    def change_page(self, page_name):
        mapping = {
            "dashboard": "dashboard_page",
            "research": "etsy_page",
            "listings": "listings_page",
            "shops": "shops_page",
            "ingredients": "ingredients_page",
            "analytics": "analytics_page",
            "projects": "projects_page",
            "suppliers": "suppliers_page",
            "settings": "settings_page"
        }
        
        attr_name = mapping.get(page_name)
        if not attr_name:
            logging.warning("Unknown page: %s", page_name)
            return

        old_page = self.stack.currentWidget()
        if old_page and hasattr(old_page, "on_leave"):
            old_page.on_leave()

        page = getattr(self, attr_name, None)
        if page is None:
            # Initialize page
            page = self._initialize_page(page_name)
            setattr(self, attr_name, page)
            self.stack.addWidget(page)
            
        self.stack.setCurrentWidget(page)
        if hasattr(page, "on_enter"):
            page.on_enter()
        elif hasattr(page, "refresh"):
            page.refresh()
            
        self._log_resource_usage()

    def _log_resource_usage(self):
        import gc
        import threading

        from PySide6.QtCore import QObject, QTimer
        
        # Count QObjects and QTimers via GC
        all_objects = gc.get_objects()
        qobjects_count = 0
        active_timers_count = 0
        
        for obj in all_objects:
            try:
                if isinstance(obj, QObject):
                    qobjects_count += 1
                    if isinstance(obj, QTimer) and obj.isActive():
                        active_timers_count += 1
            except (RuntimeError, ReferenceError):
                pass

        logging.debug(
            "Resource usage: active_jobs=%d active_threads=%d active_timers=%d active_qobjects=%d",
            len(self.worker_manager.active_jobs),
            threading.active_count(),
            active_timers_count,
            qobjects_count,
        )

    def _initialize_page(self, page_name):
        if page_name == "listings":
            page = ListingsPage()
            page.help_key = "listings"
            page.load_from_repository(self.service.repository)
            return page
        elif page_name == "shops":
            page = ShopsPage(self.shop_repository)
            page.help_key = "shops"
            return page
        elif page_name == "ingredients":
            page = IngredientsPage(self.ingredient_repository)
            page.help_key = "ingredients"
            return page
        elif page_name == "analytics":
            page = AnalyticsPage(self.analytics_service)
            page.help_key = "analytics"
            return page
        elif page_name == "projects":
            page = ProjectsPage(self.project_repository)
            page.help_key = "projects"
            return page
        elif page_name == "suppliers":
            page = SuppliersPage(self.supplier_repository)
            page.help_key = "suppliers"
            return page
        elif page_name == "settings":
            page = SettingsPage(
                self.settings_service, self.service.blacklist_repository, AIProviderFactory,
                self.apply_theme, self.refresh_ai_provider,
            )
            page.help_key = "settings"
            return page
        return None

    def start_scraping(self):
        Instrumentation.reset_pipeline()
        Instrumentation.record_search_timing("T0")
        Instrumentation.update_pipeline("Keyword", "Running")
        keyword = self.keyword.text().strip()
        if not self._validate_search_input(keyword):
            return

        self.products = []
        self._product_map = {}
        self._product_row_map = {}
        self._item_map = {}
        self._prepare_ui_for_search()
        
        self.etsy_page.refresh()
        pages = self.pages.value()
        
        self.worker_manager.submit(
            self.search_controller.perform_search,
            keyword, pages, 
            lambda c, t, p=None: self.searchProgress.emit(c, t, p),
            name="etsy_search",
            owner=self.etsy_page,
            generation=self.etsy_page.generation,
            callback=self._on_search_finished,
            error_callback=self._on_search_error
        )

    def _validate_search_input(self, keyword):
        if not keyword:
            QMessageBox.warning(self, "Search Error", "Please enter a keyword.")
            return False
        return True

    def _prepare_ui_for_search(self):
        self.statusBar().showMessage("Searching Etsy...")
        self.progress.setValue(5)
        self.start_button.setEnabled(False)
        self.start_button.setText("Searching...")
        self.table.setRowCount(0)
        self.details.clear()

    def _update_search_progress(self, current, total, products=None):
        # Scale 5% to 50% for search phase
        val = 5 + int((current / total) * 45)
        self.progress.setValue(val)
        
        if products:
            start_row = len(self.products)
            self.table.append_products(products)
            self.products.extend(products)
            for i, p in enumerate(products):
                lid = str(p.listing_id)
                self._product_map[lid] = p
                self._product_row_map[lid] = start_row + i
            self.statusBar().showMessage(f"Searching Etsy... found {len(self.products)} listings")

    def _on_search_finished(self, result):
        logger = logging.getLogger("MainWindow")
        logger.info(f"SIGNAL RECEIVED: _on_search_finished (result={type(result)})")
        ok, data = result
        if not ok:
            logger.error(f"Search failed in worker: {data}")
            self._on_search_error(data)
            return

        products, search_stats, keyword = data
        logger.info(f"Search finished successfully: {len(products)} products found")
        
        # After search phase, we are at 50%
        self.progress.setValue(50)
        Instrumentation.update_pipeline("Populate UI", "Running")

        self.statusBar().showMessage(
            f"Loading details for {len(products)} products..."
        )
        
        logger.info("Calling search_controller.start_loader")
        gen = getattr(self.etsy_page, 'generation', None)
        self.search_controller.start_loader(products, search_stats, keyword, generation=gen)
        logger.info("search_controller.start_loader returned")
        
        if self.listings_page: self.listings_page.refresh()
        if self.dashboard_page: self.dashboard_page.refresh()
        if self.shops_page: self.shops_page.refresh()
        if self.analytics_page: self.analytics_page.refresh()
        self.ai_context_service.set_search_results(products)
        self.settings_service.add_recent_search(keyword)
        
        self.start_button.setEnabled(True)
        self.start_button.setText("Search Etsy")

    def _on_search_error(self, message):
        QMessageBox.critical(self, "Search Error", f"An error occurred during search:\n{message}")
        self.statusBar().showMessage("Search Failed")
        self.progress.setValue(0)
        self.start_button.setEnabled(True)
        self.start_button.setText("Search Etsy")

    def run_repair_tool(self):
        from providers.scrapedo import ScrapeDoProvider
        from tools.repair_listings import ListingRepairTool

        reply = QMessageBox.question(
            self, "Repair Database",
            "This will scan the database for incomplete listings and attempt to fix them via Etsy API. Continue?",
            QMessageBox.Yes | QMessageBox.No
        )

        if reply == QMessageBox.No:
            return

        self.statusBar().showMessage("Repairing database...")
        self.progress.setRange(0, 0)  # Indeterminate progress bar

        def do_repair():
            try:
                provider = ScrapeDoProvider()
                tool = ListingRepairTool(self.service.repository, provider)
                count = tool.repair_incomplete()
                return True, count
            except Exception as e:
                return False, str(e)

        def on_repair_finished(result):
            ok, data = result
            self.progress.setRange(0, 100)
            self.progress.setValue(0)
            
            if ok:
                self.statusBar().showMessage(f"Repair complete: {data} listings updated.")
                QMessageBox.information(self, "Repair Complete", f"Successfully updated {data} listings.")
                self.refresh_saved_data()
            else:
                self.statusBar().showMessage("Repair failed.")
                QMessageBox.critical(self, "Repair Error", f"An error occurred during repair:\n{data}")

        self.worker_manager.submit(
            do_repair,
            name="db_repair",
            callback=on_repair_finished
        )
