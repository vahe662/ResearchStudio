from ui.instrumentation import Instrumentation
import logging
from PySide6.QtWidgets import (
    QVBoxLayout, QWidget, QLabel, QTextEdit, QTabWidget, 
    QTreeWidget, QTreeWidgetItem, QProgressBar, QHBoxLayout,
    QPushButton, QScrollArea, QFrame, QSplitter, QFileDialog, QApplication
)
from PySide6.QtCore import Qt, QTimer, QObject
from PySide6.QtGui import QColor, QFont
from ui.widgets.base_widgets import StandardDock
from ui.debug.debug_manager import DebugManager
import os
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
import threading
import gc
import time

class DeveloperDiagnosticsDock(StandardDock):
    def __init__(self, main_window, context_service, parent=None):
        super().__init__("Developer Diagnostics", parent, help_key="developer_diagnostics")
        self.main_window = main_window
        self.context_service = context_service
        self.worker_manager = main_window.worker_manager
        self.setObjectName("developerDiagnosticsDock")
        self.setMinimumWidth(450)
        
        self._snapshotted_hangs = set() # Track already snapshotted listing IDs
        
        self.tabs = QTabWidget()
        self.main_layout.addWidget(self.tabs)
        
        # 1. Summary Tab
        self.summary_tab = QWidget()
        self.summary_layout = QVBoxLayout(self.summary_tab)
        self.summary_scroll = QScrollArea()
        self.summary_scroll.setWidgetResizable(True)
        self.summary_content = QWidget()
        self.summary_content_layout = QVBoxLayout(self.summary_content)
        self.summary_scroll.setWidget(self.summary_content)
        self.summary_layout.addWidget(self.summary_scroll)
        self.tabs.addTab(self.summary_tab, "Summary")
        
        # 2. Pipeline Tab
        self.pipeline_tab = QTreeWidget()
        self.pipeline_tab.setHeaderLabels(["Stage", "Status", "Duration"])
        self.pipeline_tab.setColumnWidth(0, 150)
        self.tabs.addTab(self.pipeline_tab, "Pipeline")
        
        # 3. SQL Tab
        self.sql_tab = QTreeWidget()
        self.sql_tab.setHeaderLabels(["Query", "Time (ms)"])
        self.sql_tab.setColumnWidth(0, 300)
        self.tabs.addTab(self.sql_tab, "SQL")
        
        # 4. Events Tab
        self.events_tab = QTextEdit()
        self.events_tab.setReadOnly(True)
        self.events_tab.setFont(QFont("Consolas", 9))
        self.tabs.addTab(self.events_tab, "Events")
        
        # 5. Inspector Tab
        self.inspector_tab = QTreeWidget()
        self.inspector_tab.setHeaderLabels(["Property", "Value"])
        self.tabs.addTab(self.inspector_tab, "Inspector")
        
        # Initialize Summary Content
        self.health_score_label = QLabel("Application Health: --%")
        self.health_score_label.setStyleSheet("font-size: 16px; font-weight: bold; color: green;")
        self.summary_content_layout.addWidget(self.health_score_label)
        
        self.system_group = self._create_group("System")
        self.worker_group = self._create_group("Workers")
        self.scraper_group = self._create_group("Scraper & Hydration")
        self.repository_group = self._create_group("Repository")
        self.cache_group = self._create_group("Caches")
        
        # Export/Copy Buttons
        btn_layout = QHBoxLayout()
        self.copy_btn = QPushButton("Copy Diagnostics")
        self.export_btn = QPushButton("Export Diagnostics")
        self.copy_btn.clicked.connect(lambda: self.export_diagnostics(to_clipboard=True))
        self.export_btn.clicked.connect(lambda: self.export_diagnostics(to_clipboard=False))
        btn_layout.addWidget(self.copy_btn)
        btn_layout.addWidget(self.export_btn)
        self.summary_content_layout.addLayout(btn_layout)
        
        self.timer = QTimer(self)
        self.timer.setInterval(1000) # Refresh once every second
        self.timer.timeout.connect(self.refresh)
        self.timer.start()
        
    def _create_group(self, title):
        label = QLabel(title)
        label.setStyleSheet("font-weight: bold; background: #34495e; color: white; padding: 3px;")
        self.summary_content_layout.addWidget(label)
        content = QLabel("Loading...")
        content.setStyleSheet("font-family: Consolas; padding-left: 10px;")
        self.summary_content_layout.addWidget(content)
        return content

    @Instrumentation.trace
    def refresh(self):
        # Only refresh if the dock is visible
        if not self.isVisible():
            return
            
        tracker = DebugManager.instance().listings()
        tracker.diagnostics_update_started()
        try:
            # Individual sections in separate try-blocks so one failure doesn't block others
            try:
                self._update_summary()
            except Exception as e:
                logging.getLogger(__name__).debug(f"Error updating summary: {e}")

            # Only update tabs that are visible or important
            current_tab = self.tabs.currentIndex()
            
            # Pipeline and Summary are always updated as they are small
            try:
                self._update_pipeline()
            except Exception as e:
                logging.getLogger(__name__).debug(f"Error updating pipeline: {e}")

            # SQL (Tab 1)
            if current_tab == 1:
                try:
                    self._update_sql()
                except Exception as e:
                    logging.getLogger(__name__).debug(f"Error updating SQL: {e}")

            # Events (Tab 2)
            if current_tab == 2:
                try:
                    self._update_events()
                except Exception as e:
                    logging.getLogger(__name__).debug(f"Error updating events: {e}")

            # Inspector (Tab 3) - The most expensive
            if current_tab == 3:
                try:
                    self._update_inspector()
                except Exception as e:
                    logging.getLogger(__name__).debug(f"Error updating inspector: {e}")
        finally:
            tracker.diagnostics_update_finished()

    def _update_summary(self):
        # System
        mem, cpu, uptime = 0, 0, 0
        if PSUTIL_AVAILABLE:
            try:
                process = psutil.Process(os.getpid())
                mem = process.memory_info().rss / (1024 * 1024)
                cpu = process.cpu_percent()
                uptime = time.time() - process.create_time()
            except Exception:
                mem, cpu, uptime = 0, 0, 0
        else:
            mem, cpu, uptime = 0, 0, 0
        
        sys_text = f"Memory:    {mem:.2f} MB\n"
        sys_text += f"CPU:       {cpu:.1f} %\n"
        sys_text += f"Uptime:    {int(uptime)}s\n"
        sys_text += f"Threads:   {threading.active_count()}"
        self.system_group.setText(sys_text)
        
        # Workers
        active = list(self.worker_manager.active_jobs.values())
        queue = []
        worker_text = f"Active:    {len(active)}\n"
        worker_text += f"Queued:    {len(queue)}\n"
        worker_text += f"Total:     {self.worker_manager.worker_counter}"
        self.worker_group.setText(worker_text)
        
        # Scraper
        scraper = Instrumentation.scraper_stats
        hydration = Instrumentation.hydration_stats
        scrap_text = f"Server IDs: {hydration['server']}\n"
        scrap_text += f"Hydrated:   {hydration['hydrated']}\n"
        scrap_text += f"Duplicates: {hydration['duplicates']}\n"
        scrap_text += f"Success %:  {scraper.get('success_rate', 0):.1f}%\n"
        scrap_text += f"Avg Time:   {scraper.get('avg_download_time', 0):.2f}s"
        self.scraper_group.setText(scrap_text)
        
        # Repository
        repo = self.main_window.service.repository
        repo_text = f"Listings:   {repo.count()}\n"
        # We can add more repo stats if needed
        self.repository_group.setText(repo_text)
        
        # Cache
        cache = Instrumentation.cache_stats
        cache_text = ""
        for name, stats in cache.items():
            total = stats["hits"] + stats["misses"]
            rate = (stats["hits"] / total * 100) if total > 0 else 0
            cache_text += f"{name.title()}: {rate:.1f}% ({stats['hits']}/{total})\n"
        self.cache_group.setText(cache_text.strip())
        
        # Health Score (Mock logic for now)
        score = 100
        if len(queue) > 10: score -= 10
        if mem > 500: score -= 20
        if Instrumentation.errors: score -= min(30, len(Instrumentation.errors) * 5)
        
        self.health_score_label.setText(f"Application Health: {score}%")
        if score < 60:
            style = "font-size: 16px; font-weight: bold; color: red;"
            btn_style = "color: red; font-weight: bold; border: none; padding: 0px 5px;"
        elif score < 90:
            style = "font-size: 16px; font-weight: bold; color: orange;"
            btn_style = "color: orange; font-weight: bold; border: none; padding: 0px 5px;"
        else:
            style = "font-size: 16px; font-weight: bold; color: green;"
            btn_style = "color: green; font-weight: bold; border: none; padding: 0px 5px;"
            
        self.health_score_label.setStyleSheet(style)
        if hasattr(self.main_window, 'health_score_btn'):
            self.main_window.health_score_btn.setText(f"Health: {score}%")
            self.main_window.health_score_btn.setStyleSheet(btn_style)

    def _update_pipeline(self):
        self.pipeline_tab.clear()
        stages = ["Keyword", "GET Search Page", "Extract IDs", "Hydration", "Merge", "Save", "Populate UI", "AI Analysis"]
        for stage in stages:
            data = Instrumentation.pipeline_stages.get(stage, {"status": "Pending", "duration": 0})
            item = QTreeWidgetItem([stage, data["status"], f"{data['duration'] or 0:.0f}ms"])
            if data["status"] == "Running":
                item.setForeground(1, QColor("blue"))
            elif data["status"] == "Completed":
                item.setForeground(1, QColor("green"))
            elif data["status"] == "Failed":
                item.setForeground(1, QColor("red"))
            self.pipeline_tab.addTopLevelItem(item)

    def _update_sql(self):
        # Show last 20 queries
        self.sql_tab.clear()
        for q in reversed(Instrumentation.sql_queries[-20:]):
            query_brief = q["query"].replace("\n", " ").strip()[:100]
            item = QTreeWidgetItem([query_brief, f"{q['duration']:.2f}"])
            if q["duration"] > 100:
                item.setForeground(1, QColor("orange"))
            if q["duration"] > 500:
                item.setForeground(1, QColor("red"))
            self.sql_tab.addTopLevelItem(item)

    def _update_events(self):
        text = ""
        for e in reversed(Instrumentation.events[-100:]):
            t_str = time.strftime("%H:%M:%S", time.localtime(e["time"]))
            text += f"[{t_str}] [{e['category']}] {e['message']}\n"
        
        if Instrumentation.errors:
            text += "\n--- ERRORS ---\n"
            for err in reversed(Instrumentation.errors[-10:]):
                 t_str = time.strftime("%H:%M:%S", time.localtime(err["time"]))
                 text += f"[{t_str}] [{err['component']}] {err['exception']}\n"
                 
        self.events_tab.setText(text)

    def _update_inspector(self):
        self.inspector_tab.clear()
        debug = DebugManager.instance()
        now = time.time()

        # 1. Active Listings (Use efficient methods)
        active_listings = debug.listings().get_active_listings()
        failed_listings = debug.listings().get_failed_listings()
        completed_count = debug.listings().get_completed_listings_count()
        
        # Listings waiting longer than 10 seconds (in the same stage)
        stalled_listings = []
        for l in active_listings:
            last_act = l.get("last_activity", 0)
            if now - last_act > 10 and l.get("current_stage") not in ("Discovered", "Queued"):
                stalled_listings.append(l)

        # Sort active listings by priority
        stage_priority = {
            "Downloading": 1,
            "Downloaded": 1.5,
            "Parsing": 2,
            "Parsed": 2.5,
            "Saving": 3,
            "Saved": 3.5,
            "UpdatingUI": 4,
            "Queued": 5,
            "Discovered": 6
        }
        active_listings.sort(key=lambda x: stage_priority.get(x.get("current_stage"), 99))

        # Helper to add listing item
        def add_listing_item(parent, data, is_stalled=False):
            lid = data.get("listing_id")
            stage = data.get("current_stage", "Unknown")
            state = data.get("current_state", "Unknown")
            last_act = data.get("last_activity", 0)
            
            display_stage = f"{stage} ({state})"
            if is_stalled and (now - last_act > 30):
                display_stage += " [Possible Hang]"
            elif is_stalled:
                display_stage += " [Stalled > 10s]"

            l_item = QTreeWidgetItem(parent, [f"Listing {lid}", display_stage])
            
            if now - last_act > 30 and stage not in ("Completed", "Failed", "Discovered", "Queued"):
                l_item.setForeground(0, QColor("red"))
                l_item.setForeground(1, QColor("red"))
                # Snapshot logic...
                if lid not in self._snapshotted_hangs:
                    worker_name = data.get("worker_name")
                    worker_thread = None
                    if worker_name:
                         for t in threading.enumerate():
                             if t.name == worker_name:
                                 worker_thread = t
                                 break
                    debug.listings().capture_snapshot(lid, worker_thread)
                    self._snapshotted_hangs.add(lid)
            elif is_stalled:
                l_item.setForeground(1, QColor("orange"))
            elif stage == "Failed":
                l_item.setForeground(1, QColor("red"))
            
            QTreeWidgetItem(l_item, ["Keyword", str(data.get("keyword"))])
            QTreeWidgetItem(l_item, ["Worker", str(data.get("worker_name"))])
            QTreeWidgetItem(l_item, ["Running Time", f"{data.get('total_runtime', 0):.2f}s"])
            QTreeWidgetItem(l_item, ["Last Activity", f"{now - last_act:.1f}s ago"])
            
            if data.get("last_error"):
                err_item = QTreeWidgetItem(l_item, ["Last Error", str(data.get("last_error"))])
                err_item.setForeground(1, QColor("red"))
            
            if data.get("timeline"):
                tl_root = QTreeWidgetItem(l_item, ["Timeline", f"{len(data['timeline'])} events"])
                for event in data["timeline"]:
                     t_str = time.strftime("%H:%M:%S", time.localtime(event["time"]))
                     QTreeWidgetItem(tl_root, [t_str, f"{event['stage']} ({event['state']})"])
            
            # Add worker stack trace if available
            if data.get("worker_stack_trace"):
                st_root = QTreeWidgetItem(l_item, ["Worker Stack Trace", "Click to view"])
                st_item = QTreeWidgetItem(st_root, ["Stack", data["worker_stack_trace"]])
                st_item.setFont(0, QFont("Consolas", 8))

        # 1. Stalled Listings Section
        if stalled_listings:
            stalled_root = QTreeWidgetItem(["STALLED LISTINGS (>10s)", f"Count: {len(stalled_listings)}"])
            stalled_root.setForeground(0, QColor("orange"))
            for l in stalled_listings:
                add_listing_item(stalled_root, l, is_stalled=True)
            self.inspector_tab.addTopLevelItem(stalled_root)
            stalled_root.setExpanded(True)

        # 2. Active Listings Section
        active_root = QTreeWidgetItem(["Active Listings", f"Total: {len(active_listings)}"])
        for data in active_listings:
            add_listing_item(active_root, data)
        self.inspector_tab.addTopLevelItem(active_root)
        active_root.setExpanded(True)

        # 3. Failed Listings Section
        if failed_listings:
            failed_root = QTreeWidgetItem(["Failed Listings", f"Total: {len(failed_listings)}"])
            failed_root.setForeground(0, QColor("red"))
            for data in failed_listings:
                add_listing_item(failed_root, data)
            self.inspector_tab.addTopLevelItem(failed_root)

        # 4. Completed Listings
        comp_root = QTreeWidgetItem(["Completed (Collapsed)", f"Total: {completed_count}"])
        self.inspector_tab.addTopLevelItem(comp_root)
        
        # 5. Workers
        workers = debug.worker().get_all_workers()
        workers_root = QTreeWidgetItem(["Workers (Collapsed)", f"Active: {len(workers)}"])
        self.inspector_tab.addTopLevelItem(workers_root)

        # 6. Performance Metrics
        perf = debug.performance().get_all_metrics()
        perf_root = QTreeWidgetItem(["Performance (Collapsed)", f"Metrics: {len(perf)}"])
        self.inspector_tab.addTopLevelItem(perf_root)

        # 7. Database & HTTP
        db_root = QTreeWidgetItem(["Database & HTTP (Collapsed)", ""])
        self.inspector_tab.addTopLevelItem(db_root)

    def _add_inspector_obj(self, name, obj):
        if not obj: return
        root = QTreeWidgetItem([name, str(type(obj).__name__)])
        try:
            if hasattr(obj, "isVisible"):
                QTreeWidgetItem(root, ["Visible", str(obj.isVisible())])
            if hasattr(obj, "generation"):
                QTreeWidgetItem(root, ["Generation", str(obj.generation)])
            if hasattr(obj, "objectName"):
                QTreeWidgetItem(root, ["Name", obj.objectName()])
            if isinstance(obj, QWidget):
                QTreeWidgetItem(root, ["Children", str(len(obj.children()))])
        except:
            pass
        self.inspector_tab.addTopLevelItem(root)

    def export_diagnostics(self, to_clipboard=False):
        """
        Aggregates all diagnostic information into a single text report.
        Can copy to clipboard or save to a file.
        """
        def safe_fmt(val, fmt="{:.2f}", default="N/A"):
            if val is None: return default
            try:
                return fmt.format(val)
            except:
                return default

        debug = DebugManager.instance()
        now = time.time()
        report = []
        report.append("===== ETSY RESEARCH STUDIO - DIAGNOSTIC REPORT =====")
        report.append(f"Timestamp: {time.ctime(now)}")
        report.append(f"Uptime: {int(time.time() - psutil.Process(os.getpid()).create_time()) if PSUTIL_AVAILABLE else 'N/A'}s")
        report.append("")

        # 1. Summary
        report.append("--- SUMMARY ---")
        report.append(f"System: {self.system_group.text()}")
        report.append(f"Workers: {self.worker_group.text()}")
        report.append(f"Scraper: {self.scraper_group.text()}")
        report.append(f"Repository: {self.repository_group.text()}")
        report.append(f"Caches: {self.cache_group.text()}")
        report.append("")

        # 2. Pipeline State
        report.append("--- PIPELINE STATE ---")
        for stage in ["Keyword", "GET Search Page", "Extract IDs", "Hydration", "Merge", "Save", "Populate UI", "AI Analysis"]:
            data = Instrumentation.pipeline_stages.get(stage, {"status": "Pending", "duration": 0})
            duration_str = safe_fmt(data.get('duration'), "{:.0f}")
            report.append(f"{stage:<20}: {data['status']} ({duration_str}ms)")
        report.append("")

        # 3. Active Listings & Inspector Details
        report.append("--- ACTIVE LISTINGS ---")
        listings = debug.listings().get_all_listings()
        active = [l for l in listings.values() if l.get("current_stage") not in ("Completed", "Failed")]
        report.append(f"Count: {len(active)}")
        for l in active:
            lid = l.get("listing_id")
            runtime_str = safe_fmt(l.get('total_runtime'), "{:.2f}")
            last_act_val = l.get('last_activity')
            last_act_str = safe_fmt(now - last_act_val if last_act_val is not None else None, "{:.1f}")
            report.append(f"Listing {lid} | Stage: {l.get('current_stage')} | State: {l.get('current_state')} | Worker: {l.get('worker_name')}")
            report.append(f"  Runtime: {runtime_str}s | Last Activity: {last_act_str}s ago")
            if l.get("last_error"):
                report.append(f"  ERROR: {l.get('last_error')}")
            if l.get("worker_stack_trace"):
                report.append("  Stack Trace:")
                report.append(l.get("worker_stack_trace"))
        report.append("")

        # 4. Performance Summary (Tracker output style)
        report.append("--- PERFORMANCE SUMMARY ---")
        # Access the formatted report directly from tracker if possible, or replicate
        # We'll replicate the core metrics
        tracker = debug.listings()
        report.append(f"Completed: {tracker._completed_count}")
        report.append("Stage Timings (Avg ms):")
        for key in tracker._cumulative_times:
            count = tracker._stage_counts.get(key, 0)
            avg = (tracker._cumulative_times[key] / count * 1000) if count > 0 else 0
            report.append(f"  {key:<20}: {avg:.1f} ms ({count} execs)")
        report.append("")

        # 5. SQL & Database Activity
        report.append("--- DATABASE ACTIVITY (Last 50 Queries) ---")
        for q in Instrumentation.sql_queries[-50:]:
            dur_str = safe_fmt(q.get('duration'), "{:.2f}")
            report.append(f"[{dur_str}ms] {q['query'][:200]}...")
        report.append("")

        # 6. HTTP Activity
        report.append("--- HTTP ACTIVITY (Recent) ---")
        # Fetch from HttpTracker if it exists
        if hasattr(debug, 'http'):
            http_stats = debug.http().get_all_requests()
            for req in list(http_stats.values())[-20:]:
                dur_str = safe_fmt(req.get('duration'), "{:.2f}")
                report.append(f"[{req.get('status', '???')}] {req.get('method')} {req.get('url')} ({dur_str}s)")
        report.append("")

        # 7. Thread Information
        report.append("--- THREADS ---")
        for t in threading.enumerate():
            report.append(f"ID: {t.ident} | Name: {t.name} | Alive: {t.is_alive()} | Daemon: {t.daemon}")
        report.append("")

        # 8. Signals & Errors
        report.append("--- RECENT SIGNALS ---")
        for s in Instrumentation.events[-50:]:
            report.append(f"[{s['category']}] {s['message']}")
        
        if Instrumentation.errors:
            report.append("\n--- ERRORS ---")
            for e in Instrumentation.errors[-20:]:
                report.append(f"[{e['component']}] {e['exception']}")
        
        full_report = "\n".join(report)

        if to_clipboard:
            QApplication.clipboard().setText(full_report)
            logging.getLogger(__name__).info("Diagnostics copied to clipboard.")
        else:
            filename, _ = QFileDialog.getSaveFileName(self, "Export Diagnostics", f"debug_report_{int(time.time())}.txt", "Text Files (*.txt)")
            if filename:
                with open(filename, "w", encoding="utf-8") as f:
                    f.write(full_report)
                logging.getLogger(__name__).info(f"Diagnostics exported to {filename}")
