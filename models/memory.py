class Memory:
    def __init__(self, custom_name: str = None, 
                vendor: str = None,
                part_number: str = None,
                size: str = None, # 2x8GB
                module_speed: str = None, # 3200 MHz
                speed: str = None, # PC4-25600
                type: str = None, # DDR4
                chips: str = None,
                timings: str = None, # 16-18-18-38
                voltage: str = None, # 1.35V
                socket: str = None, # DIMM
                created_at: str = None,
                updated_at: str = None,
                motherboard_id: int = None,
                id: int = None):

                self.custom_name = custom_name
                self.vendor = vendor
                self.part_number = part_number
                self.size = size
                self.module_speed = module_speed
                self.speed = speed
                self.type = type
                self.chips = chips
                self.timings = timings
                self.voltage = voltage
                self.socket = socket
                self.created_at = created_at
                self.updated_at = updated_at
                self.motherboard_id = motherboard_id
                self.id = id
    @classmethod
    def from_dict(cls, data: dict):
        return cls(
            custom_name=data.get("custom_name"),
            vendor=data.get("vendor"),
            part_number=data.get("part_number"),
            size=data.get("size"),
            module_speed=data.get("module_speed"),
            speed=data.get("speed"),
            type=data.get("type"),
            chips=data.get("chips"),
            timings=data.get("timings"),
            voltage=data.get("voltage"),
            socket=data.get("socket"),
            created_at=data.get("created_at"),
            updated_at=data.get("updated_at"),
            motherboard_id=data.get("motherboard_id"),
            id=data.get("id")
        )
    
    def to_dict(self):
        return {
            "custom_name": self.custom_name,
            "vendor": self.vendor,
            "part_number": self.part_number,
            "size": self.size,
            "module_speed": self.module_speed,
            "speed": self.speed,
            "type": self.type,
            "chips": self.chips,
            "timings": self.timings,
            "voltage": self.voltage,
            "socket": self.socket,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "motherboard_id": self.motherboard_id,
            "id": self.id
        }
    
    def __str__(self):
        return f"Memory(custom_name={self.custom_name}, vendor={self.vendor}, part_number={self.part_number}, size={self.size}, module_speed={self.module_speed}, speed={self.speed}, type={self.type}, chips={self.chips}, timings={self.timings}, voltage={self.voltage}, socket={self.socket}, created_at={self.created_at}, updated_at={self.updated_at}, motherboard_id={self.motherboard_id}, id={self.id})"
    