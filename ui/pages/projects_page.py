import sqlite3

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QMessageBox, QPushButton, QTableWidget, QTableWidgetItem, QTextEdit,
    QVBoxLayout, QWidget,
)


from ui.pages.base_page import BasePage
from ui.workers.worker_manager import WorkerManager

class ProjectsPage(BasePage):
    STATUSES = ("Active", "On Hold", "Completed", "Archived")

    def __init__(self, repository):
        super().__init__()
        self.repository = repository
        self.selected_project_id = None
        layout = QVBoxLayout(self)
        title = QLabel("Projects")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        form = QHBoxLayout()
        self.name_input = QLineEdit()
        self.name_input.setPlaceholderText("Project name")
        self.status_box = QComboBox()
        self.status_box.addItems(self.STATUSES)
        self.save_button = QPushButton("Create Project")
        self.clear_button = QPushButton("Clear")
        form.addWidget(self.name_input)
        form.addWidget(self.status_box)
        form.addWidget(self.save_button)
        form.addWidget(self.clear_button)
        layout.addLayout(form)

        self.description_input = QTextEdit()
        self.description_input.setPlaceholderText("Project notes and research objectives...")
        self.description_input.setFixedHeight(80)
        layout.addWidget(self.description_input)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["Project", "Status", "Description", "Created", "Updated"])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setAlternatingRowColors(True)
        self.table.setSortingEnabled(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Interactive)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        header.setSectionResizeMode(2, QHeaderView.Stretch)
        header.setSectionResizeMode(3, QHeaderView.Interactive)
        header.setSectionResizeMode(4, QHeaderView.Interactive)
        self.table.setColumnWidth(0, 150)
        self.table.setColumnWidth(1, 100)
        self.table.setColumnWidth(3, 150)
        self.table.setColumnWidth(4, 150)
        layout.addWidget(self.table)

        actions = QHBoxLayout()
        self.delete_button = QPushButton("Delete Selected")
        self.refresh_button = QPushButton("Refresh")
        actions.addWidget(self.delete_button)
        actions.addWidget(self.refresh_button)
        actions.addStretch()
        layout.addLayout(actions)
        self.status = QLabel("Ready")
        layout.addWidget(self.status)

        self.save_button.clicked.connect(self.save)
        self.clear_button.clicked.connect(self.clear_form)
        self.delete_button.clicked.connect(self.delete_selected)
        self.refresh_button.clicked.connect(self.refresh)
        self.table.itemSelectionChanged.connect(self.load_selected)
        # self.refresh() - removed to prevent double refresh on load

    def refresh(self):
        super().refresh()
        self.status.setText("Loading projects...")
        self.worker_manager.submit(
            self.repository.get_all, 
            name="projects_load", 
            owner=self,
            generation=self.generation,
            callback=self._on_projects_loaded
        )

    def _on_projects_loaded(self, projects):
        self.logger.info("Entering _on_projects_loaded")
        if not self.table: return
        try:
            self.table.blockSignals(True)
            self.table.setUpdatesEnabled(False)
            
            header = self.table.horizontalHeader()
            header.setSectionResizeMode(QHeaderView.Fixed)
            
            self.table.setSortingEnabled(False)
            self.table.setRowCount(len(projects))
            for row_index, project in enumerate(projects):
                values = [project["name"], project["status"], project["description"], project["created_at"], project["updated_at"]]
                for column, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    if column == 0:
                        item.setData(Qt.UserRole, project["id"])
                    self.table.setItem(row_index, column, item)
            
            header.setSectionResizeMode(0, QHeaderView.Interactive)
            header.setSectionResizeMode(1, QHeaderView.Interactive)
            header.setSectionResizeMode(2, QHeaderView.Stretch)
            header.setSectionResizeMode(3, QHeaderView.Interactive)
            header.setSectionResizeMode(4, QHeaderView.Interactive)
            
            self.table.setSortingEnabled(True)
        except Exception as e:
            self.logger.error(f"Error in _on_projects_loaded: {e}")
        finally:
            self.table.setUpdatesEnabled(True)
            self.table.blockSignals(False)
            self.status.setText(f"{len(projects)} projects shown")
            self.logger.info("Finished _on_projects_loaded")

    def load_selected(self):
        item = self.table.item(self.table.currentRow(), 0)
        if item is None:
            return
        self.selected_project_id = item.data(Qt.UserRole)
        self.name_input.setText(item.text())
        self.status_box.setCurrentText(self.table.item(self.table.currentRow(), 1).text())
        self.description_input.setPlainText(self.table.item(self.table.currentRow(), 2).text())
        self.save_button.setText("Save Changes")

    def clear_form(self):
        self.selected_project_id = None
        self.name_input.clear()
        self.description_input.clear()
        self.status_box.setCurrentIndex(0)
        self.table.clearSelection()
        self.save_button.setText("Create Project")

    def save(self):
        name = self.name_input.text().strip()
        if not name:
            QMessageBox.warning(self, "Project", "Enter a project name.")
            return
        try:
            if self.selected_project_id is None:
                self.repository.create(name, self.description_input.toPlainText(), self.status_box.currentText())
            else:
                self.repository.update(self.selected_project_id, name, self.description_input.toPlainText(), self.status_box.currentText())
        except sqlite3.IntegrityError:
            QMessageBox.warning(self, "Project", "A project with this name already exists.")
            return
        self.clear_form()
        self.refresh()

    def delete_selected(self):
        if self.selected_project_id is None:
            return
        if QMessageBox.question(self, "Delete Project", "Delete the selected project?") != QMessageBox.Yes:
            return
        self.repository.delete(self.selected_project_id)
        self.clear_form()
        self.refresh()
