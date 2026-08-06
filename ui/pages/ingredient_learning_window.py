from PySide6.QtWidgets import (
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from analysis.ingredient_learning import IngredientLearning


class IngredientLearningWindow(QWidget):

    def __init__(self):

        super().__init__()

        self.setWindowTitle("Ingredient Learning")

        self.resize(700, 500)

        self.learning = IngredientLearning()

        layout = QVBoxLayout(self)

        self.table = QTableWidget()

        self.table.setColumnCount(2)

        self.table.setHorizontalHeaderLabels(

            [
                "Candidate",
                "Times Seen"
            ]

        )

        layout.addWidget(self.table)

        refresh = QPushButton("Refresh")

        refresh.clicked.connect(self.load)

        layout.addWidget(refresh)

        self.load()

    def load(self):

        candidates = self.learning.get_candidates()

        self.table.setRowCount(len(candidates))

        for row, item in enumerate(candidates):

            self.table.setItem(

                row,
                0,
                QTableWidgetItem(item["name"])

            )

            self.table.setItem(

                row,
                1,
                QTableWidgetItem(str(item["count"]))

            )
