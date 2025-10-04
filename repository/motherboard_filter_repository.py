from models.motherboard_filter import MotherboardFilter

class MotherboardFilterRepository:
    def __init__(self, db):
        self.db = db

    def add(self, motherboard_filter):
        self.db.cursor.execute('INSERT INTO motherboard_filters (name, type, value) VALUES (?, ?, ?)',
            (motherboard_filter.name, motherboard_filter.type, motherboard_filter.value))
        self.db.conn.commit()
        return self.db.cursor.lastrowid

    def getById(self, id):
        row = self.db.cursor.execute('SELECT * FROM motherboard_filters WHERE id = ?', (id,))
        result = row.fetchone()
        if result is None:
            return None
        return MotherboardFilter.from_dict(dict(result))
    def getAll(self):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_filters')
        result = rows.fetchall()
        filters = []
        for row in result:
            filters.append(MotherboardFilter.from_dict(dict(row)))
        return filters
    def delete(self, id):
        self.db.cursor.execute('DELETE FROM motherboard_filters WHERE id = ?', (id,))
        self.db.conn.commit()
    def update(self, motherboard_filter):
        self.db.cursor.execute(
            'UPDATE motherboard_filters SET name = ?, type = ?, value = ? WHERE id = ?',
            (motherboard_filter.name, motherboard_filter.type, motherboard_filter.value, motherboard_filter.id))
        self.db.conn.commit()
    def getByName(self, name):
        row = self.db.cursor.execute('SELECT * FROM motherboard_filters WHERE name = ?', (name,))
        result = row.fetchone()
        if result is None:
            return None
        return MotherboardFilter.from_dict(dict(result))
    def getByType(self, type):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_filters WHERE type = ?', (type,))
        result = rows.fetchall()
        filters = []
        for row in result:
            filters.append(MotherboardFilter.from_dict(dict(row)))
        return filters
    def getByValue(self, value):
        rows = self.db.cursor.execute('SELECT * FROM motherboard_filters WHERE value = ?', (value,))
        result = rows.fetchall()
        filters = []
        for row in result:
            filters.append(MotherboardFilter.from_dict(dict(row)))
        return filters
    def getByValueAndType(self, value, type):
        row = self.db.cursor.execute('SELECT * FROM motherboard_filters WHERE value = ? AND type = ?', (value, type))
        result = row.fetchone()
        if result is None:
            return None
        return MotherboardFilter.from_dict(dict(result))