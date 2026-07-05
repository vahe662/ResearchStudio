class SearchController:

    def __init__(self, service):
        self.service = service

    def search(self, keyword):
        return self.service.search(keyword)
    