class CPU:
    def __init__(self, custom_name: str = None, 
                name: str = None,
                socket: str = None,
                cores: int = None,
                frequency: float = None,
                processor: str = None,
                wattage: int = None,
                data: str = None,
                updated_at: str = None,
                motherboard_id: int = None,
                id: int = None):
        self.custom_name = custom_name
        self.name = name
        self.socket = socket
        self.cores = cores
        self.frequency = frequency
        self.processor = processor
        self.wattage = wattage
        self.data = data
        self.updated_at = updated_at
        self.motherboard_id = motherboard_id
        self.id = id

    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            custom_name=data.get("custom_name"),
            name=data.get("name"),
            socket=data.get("socket"),
            cores=data.get("cores"),
            frequency=data.get("frequency"),
            processor=data.get("processor"),
            wattage=data.get("wattage"),
            data=data.get("data"),
            updated_at=data.get("updated_at"),
            motherboard_id=data.get("motherboard_id"),
            id=data.get("id")
        )
    
    def to_dict(self):
        return {
            "custom_name": self.custom_name,
            "name": self.name,
            "socket": self.socket,
            "cores": self.cores,
            "frequency": self.frequency,
            "processor": self.processor,
            "wattage": self.wattage,
            "data": self.data,
            "updated_at": self.updated_at,
            "motherboard_id": self.motherboard_id,
            "id": self.id
        }
    
    def __str__(self):
        return f"CPU(custom_name={self.custom_name}, name={self.name}, socket={self.socket}, cores={self.cores}, frequency={self.frequency}, processor={self.processor}, wattage={self.wattage}, data={self.data}, updated_at={self.updated_at}, motherboard_id={self.motherboard_id}, id={self.id})"
    