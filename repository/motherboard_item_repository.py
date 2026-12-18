
from models.motherboard_item import MotherboardItem


class MotherboardItemRepository:
    def __init__(self, db):
        self.db = db

    def add(self, motherboard_item):
        self.db.cursor.execute('INSERT INTO motherboard_items (orig_id, title, price, link, description, category, manufacturer, created_at, updated_at, last_seen_at) VALUES (?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)',
            (motherboard_item.orig_id, motherboard_item.title, motherboard_item.price, motherboard_item.link, motherboard_item.description, motherboard_item.category, motherboard_item.manufacturer))
        self.db.conn.commit()
        return self.db.cursor.lastrowid
        
    def update(self, motherboard_item):
        self.db.cursor.execute(
            'UPDATE motherboard_items SET orig_id = ?, title = ?, price = ?, link = ?, description = ?, category = ?, manufacturer = ?, updated_at = CURRENT_TIMESTAMP, last_seen_at = CURRENT_TIMESTAMP WHERE id = ?',
            (motherboard_item.orig_id, motherboard_item.title, motherboard_item.price, motherboard_item.link, motherboard_item.description, motherboard_item.category, motherboard_item.manufacturer, motherboard_item.id))
        self.db.conn.commit()
        
    # mark the motherboard as still listed on the manufacturer site
    def touch(self, id):
        self.db.cursor.execute('UPDATE motherboard_items SET last_seen_at = CURRENT_TIMESTAMP WHERE id = ?', (id,))
        self.db.conn.commit()

    def delete(self, id):
        self.db.cursor.execute('DELETE FROM motherboard_items WHERE id = ?', (id,))

    def getById(self, id):
        row = self.db.cursor.execute('SELECT * FROM motherboard_items WHERE id = ?', (id,))
        result = row.fetchone()
        if result is None:
            return None
        result_dict = dict(result)
        return MotherboardItem.from_dict(result_dict)
    
    def getByLink(self, link):
        row = self.db.cursor.execute('SELECT * FROM motherboard_items WHERE link = ?', (link,))
        result = row.fetchone()
        if result is None:
            return None
        result_dict = dict(result)
        return MotherboardItem.from_dict(result_dict)
        
    
    def getAllMotherboardsByManufacturer(self, manufacturer):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_items WHERE manufacturer = ? ORDER BY id', (manufacturer,))
        result = rows.fetchall()
        motherboards = []
        for row in result:
            row_dict = dict(row)
            motherboards.append(MotherboardItem.from_dict(row_dict))

        return motherboards
    
    def getAllMotherboards(self, limit, offset):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_items ORDER BY id LIMIT ? OFFSET ?', (limit, offset))
        result = rows.fetchall()
        motherboards = []
        for row in result:
            row_dict = dict(row)
            motherboards.append(MotherboardItem.from_dict(row_dict))

        return motherboards
    
    def getAllMotherboardsList(self, limit, offset):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_items ORDER BY id LIMIT ? OFFSET ?', (limit, offset))
        result = rows.fetchall()
        motherboards: list[MotherboardItem] = []
        for row in result:
            row_dict = dict(row)
            motherboard_item = MotherboardItem.from_dict(row_dict)
            motherboards.append(motherboard_item.to_dict())
        return motherboards