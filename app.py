import sqlite3
import os
from datetime import datetime, date
from flask import Flask, jsonify, request, render_template, g
from flask_cors import CORS

app = Flask(__name__, template_folder='templates', static_folder='static')
CORS(app)

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'growth.db')

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def init_db():
    db = get_db()
    db.execute('''CREATE TABLE IF NOT EXISTS records (
        record_id INTEGER PRIMARY KEY AUTOINCREMENT,
        child_id INTEGER NOT NULL,
        child_name TEXT NOT NULL,
        age_months INTEGER,
        visit_date TEXT NOT NULL,
        weight_kg REAL,
        height_cm REAL,
        status TEXT DEFAULT 'normal',
        created_at TEXT DEFAULT (datetime('now', 'localtime')),
        updated_at TEXT DEFAULT (datetime('now', 'localtime'))
    )''')
    db.execute('''CREATE INDEX IF NOT EXISTS idx_records_child_id ON records(child_id)''')
    db.execute('''CREATE INDEX IF NOT EXISTS idx_records_visit_date ON records(visit_date)''')
    db.commit()

def seed_database():
    db = get_db()
    cur = db.execute('SELECT COUNT(*) FROM records')
    count = cur.fetchone()[0]
    if count > 0:
        return False

    records = [
        (1, 'Aarav Sharma',  24, '2025-01-15', 12.5, 85.0, 'normal'),
        (1, 'Aarav Sharma',  25, '2025-02-15', 12.7, 86.0, 'normal'),
        (1, 'Aarav Sharma',  26, '2025-03-15', 12.4, 87.0, 'monitor'),
        (2, 'Priya Patel',   18, '2025-01-10', 10.2, 78.0, 'normal'),
        (2, 'Priya Patel',   19, '2025-02-10', 10.5, 79.0, 'normal'),
        (2, 'Priya Patel',   20, '2025-03-10', 10.8, 80.0, 'normal'),
        (2, 'Priya Patel',   21, '2025-04-10', 11.0, 81.0, 'normal'),
        (3, 'Meena Kumari',  30, '2025-01-20', 13.0, 90.0, 'normal'),
        (3, 'Meena Kumari',  31, '2025-02-20', 12.2, 91.0, 'alert'),
        (3, 'Meena Kumari',  32, '2025-03-20', 11.5, 91.0, 'alert'),
        (4, 'Priya Singh',   15, '2025-02-05',  9.5, 74.0, 'normal'),
        (4, 'Priya Singh',   16, '2025-03-05',  9.8, 75.0, 'normal'),
        (4, 'Priya Singh',   17, '2025-04-05',  9.6, 76.0, 'monitor'),
        (5, 'Rajesh Kumar',  36, '2025-01-25', 14.5, 96.0, 'normal'),
        (5, 'Rajesh Kumar',  37, '2025-02-25', 14.7, 97.0, 'normal'),
        (5, 'Rajesh Kumar',  38, '2025-03-25', 14.7, 98.0, 'normal'),
        (6, 'Sunita Devi',   12, '2025-02-01',  8.5, 70.0, 'normal'),
        (6, 'Sunita Devi',   13, '2025-03-01', None, 71.0, 'normal'),
        (6, 'Sunita Devi',   14, '2025-04-01',  8.8, 72.0, 'normal'),
        (7, 'Lakshmi Nair',  36, '2020-06-15', 13.0, 92.0, 'normal'),
        (7, 'Lakshmi Nair',  42, '2025-04-15', 14.0, 97.0, 'normal'),
    ]

    db.executemany(
        'INSERT INTO records (child_id, child_name, age_months, visit_date, weight_kg, height_cm, status) VALUES (?, ?, ?, ?, ?, ?, ?)',
        records
    )
    db.commit()
    return True

def get_previous_record(child_id, visit_date):
    db = get_db()
    cur = db.execute(
        'SELECT * FROM records WHERE child_id = ? AND visit_date < ? ORDER BY visit_date DESC LIMIT 1',
        (child_id, visit_date)
    )
    row = cur.fetchone()
    if row:
        return dict(row)
    return None

def compute_derived(record):
    record = dict(record) if hasattr(record, 'keys') else dict(record).copy()
    child_id = record['child_id']
    visit_date = record['visit_date']

    prev = get_previous_record(child_id, visit_date)

    if prev:
        if record['weight_kg'] is not None and prev['weight_kg'] is not None:
            record['weight_change_kg'] = round(record['weight_kg'] - prev['weight_kg'], 2)
        else:
            record['weight_change_kg'] = None

        try:
            cur_d = datetime.strptime(record['visit_date'], '%Y-%m-%d')
            prv_d = datetime.strptime(prev['visit_date'], '%Y-%m-%d')
            record['days_since_last_visit'] = (cur_d - prv_d).days
        except (ValueError, TypeError):
            record['days_since_last_visit'] = None

        wc = record.get('weight_change_kg')
        if wc is not None:
            if wc < -0.5:
                record['status'] = 'alert'
            elif wc < 0:
                record['status'] = 'monitor'
            else:
                record['status'] = 'normal'
        else:
            record['status'] = record.get('status', 'normal')
    else:
        record['weight_change_kg'] = None
        record['days_since_last_visit'] = None
        if record['weight_kg'] is not None:
            record['status'] = 'baseline'

    record['previous_weight_kg'] = prev['weight_kg'] if prev else None
    return record

def validate_record(data, is_update=False):
    errors = []

    if not is_update:
        if 'child_id' not in data:
            errors.append('child_id is required')
    if 'child_name' not in data or not data['child_name'] or not str(data['child_name']).strip():
        errors.append('child_name is required and must not be empty')
    if 'visit_date' not in data or not data['visit_date']:
        errors.append('visit_date is required')
    else:
        try:
            d = datetime.strptime(str(data['visit_date']), '%Y-%m-%d')
            if d > datetime.now():
                errors.append('visit_date cannot be in the future')
        except ValueError:
            errors.append('visit_date must be in YYYY-MM-DD format')

    if 'age_months' in data and data['age_months'] is not None and data['age_months'] != '':
        try:
            age = int(data['age_months'])
            if age < 0 or age > 72:
                errors.append('age_months must be between 0 and 72')
        except (ValueError, TypeError):
            errors.append('age_months must be a valid integer')

    if 'weight_kg' in data and data['weight_kg'] is not None and data['weight_kg'] != '':
        try:
            w = float(data['weight_kg'])
            if w < 0 or w > 50:
                errors.append('weight_kg must be between 0 and 50')
        except (ValueError, TypeError):
            errors.append('weight_kg must be a valid number')

    if 'height_cm' in data and data['height_cm'] is not None and data['height_cm'] != '':
        try:
            h = float(data['height_cm'])
            if h < 0 or h > 150:
                errors.append('height_cm must be between 0 and 150')
        except (ValueError, TypeError):
            errors.append('height_cm must be a valid number')

    return errors

def record_to_dict(row):
    d = dict(row)
    if 'created_at' in d and isinstance(d['created_at'], str):
        d['created_at'] = d['created_at']
    if 'updated_at' in d and isinstance(d['updated_at'], str):
        d['updated_at'] = d['updated_at']
    return d

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/seed', methods=['POST'])
def api_seed():
    try:
        seeded = seed_database()
        if seeded:
            return jsonify({'message': 'Database seeded successfully'}), 201
        else:
            return jsonify({'message': 'Database already contains data'}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/stats', methods=['GET'])
def api_stats():
    try:
        db = get_db()
        total_records = db.execute('SELECT COUNT(*) FROM records').fetchone()[0]
        total_children = db.execute('SELECT COUNT(DISTINCT child_id) FROM records').fetchone()[0]

        all_records = db.execute('SELECT * FROM records ORDER BY child_id, visit_date').fetchall()
        alert_count = 0
        monitor_count = 0
        normal_count = 0
        baseline_count = 0

        for r in all_records:
            derived = compute_derived(r)
            s = derived['status']
            if s == 'alert':
                alert_count += 1
            elif s == 'monitor':
                monitor_count += 1
            elif s == 'baseline':
                baseline_count += 1
            else:
                normal_count += 1

        return jsonify({
            'total_records': total_records,
            'total_children': total_children,
            'alert_count': alert_count,
            'monitor_count': monitor_count,
            'normal_count': normal_count,
            'baseline_count': baseline_count,
            'at_risk_count': alert_count + monitor_count
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/children', methods=['GET'])
def api_children():
    try:
        db = get_db()
        rows = db.execute(
            'SELECT child_id, child_name, MIN(visit_date) as first_visit, MAX(visit_date) as last_visit, COUNT(*) as visit_count FROM records GROUP BY child_id ORDER BY child_name'
        ).fetchall()
        children = [dict(r) for r in rows]
        return jsonify({'children': children})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/records', methods=['GET'])
def api_records():
    try:
        db = get_db()
        search = request.args.get('search', '').strip()
        status_filter = request.args.get('status', '').strip()
        child_id = request.args.get('child_id', '').strip()
        sort_by = request.args.get('sort_by', 'visit_date')
        order = request.args.get('order', 'desc')

        allowed_sort = {'visit_date', 'child_name', 'age_months', 'weight_kg', 'record_id'}
        if sort_by not in allowed_sort:
            sort_by = 'visit_date'

        col_map = {
            'visit_date': 'r.visit_date',
            'child_name': 'r.child_name',
            'age_months': 'r.age_months',
            'weight_kg': 'r.weight_kg',
            'record_id': 'r.record_id'
        }
        sort_col = col_map[sort_by]
        sort_dir = 'DESC' if order.lower() == 'desc' else 'ASC'

        query = 'SELECT r.* FROM records r'
        params = []
        conditions = []

        if search:
            conditions.append('r.child_name LIKE ?')
            params.append(f'%{search}%')

        if child_id:
            conditions.append('r.child_id = ?')
            params.append(int(child_id))

        if status_filter:
            conditions.append('r.status = ?')
            params.append(status_filter)

        if conditions:
            query += ' WHERE ' + ' AND '.join(conditions)

        query += f' ORDER BY {sort_col} {sort_dir}'

        rows = db.execute(query, params).fetchall()
        records = []
        for r in rows:
            derived = compute_derived(r)
            records.append(derived)

        if status_filter in ('alert', 'monitor', 'normal', 'baseline'):
            records = [r for r in records if r.get('status') == status_filter]

        return jsonify({'records': records, 'total': len(records)})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/records/<int:record_id>', methods=['GET'])
def api_get_record(record_id):
    try:
        db = get_db()
        row = db.execute('SELECT * FROM records WHERE record_id = ?', (record_id,)).fetchone()
        if row is None:
            return jsonify({'error': 'Record not found'}), 404
        derived = compute_derived(row)
        return jsonify({'record': derived})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/records', methods=['POST'])
def api_create_record():
    try:
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body must be JSON'}), 400

        errors = validate_record(data)
        if errors:
            return jsonify({'error': 'Validation failed', 'details': errors}), 422

        child_id = data.get('child_id')
        if child_id is None:
            db = get_db()
            existing = db.execute(
                'SELECT child_id FROM records WHERE child_name = ? ORDER BY record_id DESC LIMIT 1',
                (str(data['child_name']).strip(),)
            ).fetchone()
            if existing:
                child_id = existing['child_id']
            else:
                max_id = db.execute('SELECT MAX(child_id) FROM records').fetchone()[0]
                child_id = (max_id or 0) + 1

        db = get_db()
        cur = db.execute(
            '''INSERT INTO records (child_id, child_name, age_months, visit_date, weight_kg, height_cm, status)
               VALUES (?, ?, ?, ?, ?, ?, 'normal')''',
            (
                child_id,
                str(data['child_name']).strip(),
                int(data['age_months']) if data.get('age_months') not in (None, '', 0) else None,
                str(data['visit_date']),
                float(data['weight_kg']) if data.get('weight_kg') not in (None, '', 0) else None,
                float(data['height_cm']) if data.get('height_cm') not in (None, '', 0) else None
            )
        )
        db.commit()
        record_id = cur.lastrowid

        row = db.execute('SELECT * FROM records WHERE record_id = ?', (record_id,)).fetchone()
        derived = compute_derived(row)
        return jsonify({'record': derived, 'message': 'Record created successfully'}), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/records/<int:record_id>', methods=['PUT'])
def api_update_record(record_id):
    try:
        db = get_db()
        existing = db.execute('SELECT * FROM records WHERE record_id = ?', (record_id,)).fetchone()
        if existing is None:
            return jsonify({'error': 'Record not found'}), 404

        data = request.get_json()
        if not data:
            return jsonify({'error': 'Request body must be JSON'}), 400

        errors = validate_record(data, is_update=True)
        if errors:
            return jsonify({'error': 'Validation failed', 'details': errors}), 422

        fields = []
        params = []

        for field in ['child_name', 'age_months', 'visit_date', 'weight_kg', 'height_cm']:
            if field in data:
                fields.append(f'{field} = ?')
                val = data[field]
                if field in ('age_months',) and val not in (None, '', 0):
                    params.append(int(val))
                elif field in ('weight_kg', 'height_cm') and val not in (None, '', 0):
                    params.append(float(val))
                elif val in (None, '', 0):
                    params.append(None)
                else:
                    params.append(str(val) if field == 'child_name' else val)

        if fields:
            if 'child_name' in data:
                fields.append('child_name = ?')
            fields.append("updated_at = datetime('now', 'localtime')")
            query = f'UPDATE records SET {", ".join(fields)} WHERE record_id = ?'
            params.append(record_id)
            db.execute(query, params)
            db.commit()

            if 'child_name' in data:
                new_name = str(data['child_name']).strip()
                db.execute('UPDATE records SET child_name = ? WHERE child_id = ? AND record_id = ?',
                          (new_name, existing['child_id'], record_id))
                db.commit()

        row = db.execute('SELECT * FROM records WHERE record_id = ?', (record_id,)).fetchone()
        derived = compute_derived(row)
        return jsonify({'record': derived, 'message': 'Record updated successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/records/<int:record_id>', methods=['DELETE'])
def api_delete_record(record_id):
    try:
        db = get_db()
        existing = db.execute('SELECT * FROM records WHERE record_id = ?', (record_id,)).fetchone()
        if existing is None:
            return jsonify({'error': 'Record not found'}), 404

        db.execute('DELETE FROM records WHERE record_id = ?', (record_id,))
        db.commit()
        return jsonify({'message': 'Record deleted successfully'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/reset', methods=['POST'])
def api_reset():
    try:
        db = get_db()
        db.execute('DROP TABLE IF EXISTS records')
        db.commit()
        init_db()
        seed_database()
        return jsonify({'message': 'Database reset and reseeded'})
    except Exception as e:
        return jsonify({'error': str(e)}), 500

if __name__ == '__main__':
    with app.app_context():
        init_db()
        seeded = seed_database()
        if seeded:
            print('Database seeded with sample data')
    app.run(debug=True, host='0.0.0.0', port=5000)
