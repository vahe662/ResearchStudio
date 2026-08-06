from PySide6.QtWidgets import QVBoxLayout, QWidget


class ResearchPage(QWidget):

    def __init__(self):
        super().__init__()

        self.layout = QVBoxLayout()

        self.setLayout(self.layout)
