class Device:
    def __init__(self, id: int = None, 
                 motherboard_id: int = None,
                 type: str = None,
                    vendor: str = None,
                    model: str = None,
                    interface: str = None,
                    data: str = None):
        self.id = id
        self.motherboard_id = motherboard_id
        self.type = type
        self.vendor = vendor
        self.model = model
        self.interface = interface
        self.data = data

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            id=data.get("id"),
            motherboard_id=data.get("motherboard_id"),
            type=data.get("type"),
            vendor=data.get("vendor"),
            model=data.get("model"),
            interface=data.get("interface"),
            data=data.get("data")
        )

    def to_dict(self):
        return {
            "id": self.id,
            "motherboard_id": self.motherboard_id,
            "type": self.type,
            "vendor": self.vendor,
            "model": self.model,
            "interface": self.interface,
            "data": self.data
        }
    
    def __str__(self):
        return f"Device(id={self.id}, motherboard_id={self.motherboard_id}, type={self.type}, vendor={self.vendor}, model={self.model}, interface={self.interface}, data={self.data})"