class MotherboardFilter:
    def __init__(self, name=None, type=None, value=None):
        self.name = name
        self.type = type
        self.value = value

    def to_dict(self):
        return {
            "name": self.name,
            "type": self.type,
            "value": self.value
        }

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data.get("name"),
            type=data.get("type"),
            value=data.get("value")
        )
    
    def to_json(self):
        import json
        return json.dumps(self.to_dict())