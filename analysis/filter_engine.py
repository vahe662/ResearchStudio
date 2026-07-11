class FilterEngine:

    def __init__(self):

        # Reject these listings
        self.blacklist = [

            "mold",
            "molds",

            "cutter",
            "cutters",

            "stamp",
            "stamps",

            "soap dish",
            "soap dishes",

            "soap dispenser",

            "making kit",

            "supplies",

            "lye",

            "mica",

            "pigment",

            "colorant",

            "fragrance oil",

            "essential oil",

            "packaging",

            "label",

            "box",

            "rack",

            "thermometer",

            "pitcher",

            "wax melter",
        ]

    def accept(self, title):

        title = title.lower()

        for word in self.blacklist:

            if word in title:
                return False

        return True