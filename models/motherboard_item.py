class MotherboardItem:
    def __init__(self, id, orig_id, title, price, link, description, category, manufacturer, created_at=None, updated_at=None, last_seen_at=None):
        self.id = id
        self.orig_id = orig_id
        self.title = title
        self.price = price
        self.link = link
        self.description = description
        self.category = category
        self.manufacturer = manufacturer
        self.created_at = created_at
        self.updated_at = updated_at
        self.last_seen_at = last_seen_at

    @classmethod
    def from_dict(self, data):
        return MotherboardItem(
            id=data["id"],
            orig_id=data["orig_id"],
            title=data["title"],
            price=data["price"],
            link=data["link"],
            description=data["description"],
            category=data["category"],
            manufacturer=data["manufacturer"],
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            last_seen_at=data.get("last_seen_at")
        )
    
    def to_dict(self):
        return {
            "id": self.id,
            "orig_id": self.orig_id,
            "title": self.title,
            "price": self.price,
            "link": self.link,
            "description": self.description,
            "category": self.category,
            "manufacturer": self.manufacturer,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "last_seen_at": self.last_seen_at
        }