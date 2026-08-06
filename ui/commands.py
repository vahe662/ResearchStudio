from PySide6.QtGui import QUndoCommand


class BlacklistCommand(QUndoCommand):
    def __init__(self, repository, rule_type, value):
        super().__init__(f"Blacklist {rule_type}: {value}")
        self.repository = repository
        self.rule_type = rule_type
        self.value = value
        self.rule_id = None

    def redo(self):
        self.rule_id = self.repository.add(self.rule_type, self.value)

    def undo(self):
        if self.rule_id:
            self.repository.delete(self.rule_id)
