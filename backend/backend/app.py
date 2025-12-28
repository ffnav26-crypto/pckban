from flask import Flask, send_from_directory, jsonify, render_template, request, session, redirect, url_for
from flask_socketio import SocketIO, emit, join_room as socket_join
from flask_cors import CORS
import eventlet
import os
import json
import time
import random

eventlet.monkey_patch()

app = Flask(__name__, 
            static_folder=os.path.join(os.path.dirname(__file__), '../frontend'),
            template_folder=os.path.join(os.path.dirname(__file__), '../templates'),
            static_url_path='')
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'frefire-draft-secret-secure-key-123')
CORS(app)

socketio = SocketIO(app, cors_allowed_origins="*", async_mode='eventlet')

PICK_SEQUENCE = [('A', 1), ('B', 2), ('A', 2), ('B', 2), ('A', 1)]
CHARACTERS = ['a124', 'alok', 'clu', 'corono', 'dimitri', 'humor', 'ignis', 'iris', 'kassie', 'koda', 'nero', 'orion', 'oscar', 'ryden', 'santino', 'skyler', 'steffie', 'tatsuya', 'wukong', 'xayn']
CHARACTERS_DIR = os.path.join(os.path.dirname(__file__), '../characters')
DATA_FILE = 'data.json'

# Main Admin Credentials (Hardcoded for security as requested)
MAIN_ADMIN_ID = "Nav"
MAIN_ADMIN_PASS = "Nav@1610"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r') as f:
            try:
                return json.load(f)
            except:
                pass
    return {'rooms': {}, 'history': [], 'admins': {}}

def save_data(data):
    with open(DATA_FILE, 'w') as f:
        json.dump(data, f, indent=4)

data = load_data()
rooms = data.get('rooms', {})
history = data.get('history', [])
sub_admins = data.get('admins', {})

def create_default_state(admin_id):
    return {
        'phase': 'ban',
        'current_team': 'A',
        'turn_number': 1,
        'banned_chars': [],
        'team_a_picks': [],
        'team_b_picks': [],
        'active': False,
        'pick_sequence_index': 0,
        'picks_this_turn': 0,
        'ready': {'A': False, 'B': False},
        'timer': 60,
        'last_tick': time.time(),
        'created_by': admin_id,
        'auth': {
            'team_a': {'id': None, 'pass': None, 'name': 'Team A'},
            'team_b': {'id': None, 'pass': None, 'name': 'Team B'},
            'spectator': {'id': None}
        }
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    if request.method == 'POST':
        aid = request.form.get('admin_id')
        apass = request.form.get('admin_pass')
        
        if aid == MAIN_ADMIN_ID and apass == MAIN_ADMIN_PASS:
            session['admin_id'] = aid
            session['is_main'] = True
            return redirect(url_for('admin_panel'))
        
        if aid in sub_admins and sub_admins[aid]['pass'] == apass:
            session['admin_id'] = aid
            session['is_main'] = False
            return redirect(url_for('admin_panel'))
            
        return "Invalid Credentials", 401
    return render_template('admin_login.html')

@app.route('/admin')
def admin_panel():
    if 'admin_id' not in session:
        return redirect(url_for('admin_login'))
    return render_template('admin.html', is_main=session.get('is_main', False))

@app.route('/draft/<room_id>')
def draft(room_id):
    return render_template('draft.html', room_id=room_id)

@app.route('/admin/manage')
def admin_manage():
    if 'admin_id' not in session or not session.get('is_main'):
        return redirect(url_for('admin_login'))
    return render_template('admin_manage.html')

@app.route('/api/characters')
def get_characters():
    return jsonify([{'id': c, 'name': c.capitalize(), 'image': f'/characters/{c}.png'} for c in CHARACTERS])

@app.route('/characters/<character>.png')
def get_character_image(character):
    # Try serving from characters dir, fallback to placeholder if not found
    try:
        # Try lowercase first
        if os.path.exists(os.path.join(CHARACTERS_DIR, f'{character}.png')):
            return send_from_directory(CHARACTERS_DIR, f'{character}.png')
        # Try capitalized version
        capitalized = character.capitalize()
        if os.path.exists(os.path.join(CHARACTERS_DIR, f'{capitalized}.png')):
            return send_from_directory(CHARACTERS_DIR, f'{capitalized}.png')
    except:
        pass
    # If no local image, we could theoretically proxy a stock one but let's just use placeholder for reliability
    return redirect('https://placehold.co/200x300/1a1a1a/ff8c00?text=' + character.capitalize())

# Track live spectators per room
live_spectators = {}

@socketio.on('create_room')
def handle_create_room(req_data):
    if 'admin_id' not in session: return
    room_id = req_data.get('room_id')
    if not room_id: return
    
    # Check if room_id is already active
    if room_id in rooms and rooms[room_id].get('active'):
        emit('error', {'message': 'This ID is already in an ongoing draft!'})
        return
    
    rooms[room_id] = create_default_state(session['admin_id'])
    rooms[room_id]['auth']['team_a'] = {'id': req_data.get('team_a_id'), 'pass': req_data.get('team_a_pass'), 'name': req_data.get('team_a_name')}
    rooms[room_id]['auth']['team_b'] = {'id': req_data.get('team_b_id'), 'pass': req_data.get('team_b_pass'), 'name': req_data.get('team_b_name')}
    spec_id = str(random.randint(100, 999))
    rooms[room_id]['auth']['spectator'] = {'id': spec_id}
    
    # Increment draft count for sub-admin
    if not session.get('is_main'):
        sub_admins[session['admin_id']]['drafts'] = sub_admins[session['admin_id']].get('drafts', 0) + 1
        
    save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
    emit('room_created', {'room_id': room_id, 'spec_id': spec_id})

def auto_stop_loop():
    while True:
        eventlet.sleep(3600) # Every 1 hour
        for rid in list(rooms.keys()):
            if rooms[rid].get('active'):
                rooms[rid]['active'] = False
                rooms[rid]['phase'] = 'complete'
                print(f"Auto-stopped room {rid} due to 1 hour limit")
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})

@socketio.on('create_sub_admin')
def handle_create_sub_admin(req_data):
    if not session.get('is_main'): return
    aid = req_data.get('id')
    apass = req_data.get('pass')
    if aid and apass:
        sub_admins[aid] = {'pass': apass, 'drafts': 0}
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
        emit('admin_list', sub_admins)

@socketio.on('delete_sub_admin')
def handle_delete_sub_admin(req_data):
    if not session.get('is_main'): return
    aid = req_data.get('id')
    if aid and aid in sub_admins:
        del sub_admins[aid]
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
        emit('admin_list', sub_admins)

@socketio.on('join_room')
def handle_join_room(req_data):
    uid, pw = req_data.get('room_id'), req_data.get('password')
    # Special case for admin joining from their panel
    if uid == 'admin' and 'admin_id' in session:
        # Need to find the room being joined
        rid = req_data.get('actual_room_id')
        if rid in rooms:
            socket_join(rid)
            emit('join_success', {'room_id': rid, 'role': 'admin'})
            emit('state_update', rooms[rid], to=rid)
            return

    for rid, rdata in rooms.items():
        auth = rdata['auth']
        role = None
        if uid == auth['team_a']['id'] and pw == auth['team_a']['pass']: role = 'team_a'
        elif uid == auth['team_b']['id'] and pw == auth['team_b']['pass']: role = 'team_b'
        elif uid == auth['spectator']['id']: role = 'spectator'
        
        if role:
            socket_join(rid)
            if role == 'spectator':
                live_spectators[rid] = live_spectators.get(rid, 0) + 1
                socketio.emit('spectator_count', {'count': live_spectators[rid]}, to=rid)
            
            emit('join_success', {'room_id': rid, 'role': role})
            emit('state_update', rdata, to=rid)
            return
    emit('error', {'message': 'Invalid ID or Password'})

@socketio.on('team_ready')
def handle_ready(req_data):
    rid, role = req_data.get('room_id'), req_data.get('role')
    if rid in rooms:
        team = 'A' if role == 'team_a' else 'B'
        rooms[rid]['ready'][team] = True
        emit('state_update', rooms[rid], to=rid)

@socketio.on('flip_coin')
def handle_flip_coin(req_data):
    rid = req_data.get('room_id')
    if rid not in rooms: return
    if not session.get('admin_id'): return
    r = rooms[rid]
    if not r['ready']['A'] or not r['ready']['B']: return
    
    winner = random.choice(['A', 'B'])
    r['current_team'] = winner # Update the starting team based on toss
    socketio.emit('coin_flip_result', {'winner': winner}, to=rid)
    socketio.emit('state_update', r, to=rid) # Broadcast state update to show current team

@socketio.on('start_draft')
def handle_start(req_data):
    rid = req_data.get('room_id')
    if rid in rooms:
        if rooms[rid]['ready']['A'] and rooms[rid]['ready']['B']:
            rooms[rid]['active'] = True
            rooms[rid]['last_tick'] = time.time()
            emit('state_update', rooms[rid], to=rid)
        else:
            emit('error', {'message': 'Both teams must be ready!'})

@socketio.on('ban_character')
def handle_ban(req_data):
    rid, char = req_data.get('room_id'), req_data.get('character')
    if rid not in rooms: return
    r = rooms[rid]
    if not r['active'] or r['phase'] != 'ban' or char in r['banned_chars']: return
    r['banned_chars'].append(char)
    r['timer'] = 60
    r['last_tick'] = time.time()
    if len(r['banned_chars']) >= 2:
        r['phase'], r['current_team'] = 'pick', 'A'
    else:
        r['current_team'] = 'B' if r['current_team'] == 'A' else 'A'
    save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
    emit('state_update', r, to=rid)

@socketio.on('pick_character')
def handle_pick(req_data):
    rid, char = req_data.get('room_id'), req_data.get('character')
    if rid not in rooms: return
    r = rooms[rid]
    if not r['active'] or r['phase'] != 'pick' or char in r['banned_chars'] or char in r['team_a_picks'] or char in r['team_b_picks']: return
    if r['current_team'] == 'A': r['team_a_picks'].append(char)
    else: r['team_b_picks'].append(char)
    r['picks_this_turn'] += 1
    r['timer'] = 60
    r['last_tick'] = time.time()
    if (len(r['team_a_picks']) + len(r['team_b_picks'])) >= 8:
        r['active'], r['phase'] = False, 'complete'
        history.append({
            'room_id': rid, 
            'final_state': {'team_a_picks': r['team_a_picks'], 'team_b_picks': r['team_b_picks']}, 
            'completed_at': time.time(),
            'created_by': r.get('created_by')
        })
    else:
        _, needed = PICK_SEQUENCE[r['pick_sequence_index']]
        if r['picks_this_turn'] >= needed:
            r['pick_sequence_index'] += 1
            r['picks_this_turn'] = 0
            r['current_team'], _ = PICK_SEQUENCE[r['pick_sequence_index']]
            r['turn_number'] += 1
    save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
    emit('state_update', r, to=rid)

@socketio.on('reset_draft')
def handle_reset(req_data):
    rid = req_data.get('room_id')
    if rid in rooms:
        auth = rooms[rid]['auth']
        creator = rooms[rid].get('created_by')
        rooms[rid] = create_default_state(creator)
        rooms[rid]['auth'] = auth
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
        emit('state_update', rooms[rid], to=rid)

@socketio.on('get_history')
def handle_get_history():
    if 'admin_id' not in session: return
    if session.get('is_main'):
        emit('history_data', history)
    else:
        filtered = [h for h in history if h.get('created_by') == session['admin_id']]
        emit('history_data', filtered)

@socketio.on('get_admins')
def handle_get_admins():
    if session.get('is_main'):
        emit('admin_list', sub_admins)

@socketio.on('disconnect')
def handle_disconnect():
    # Find which room this client was in (simplified for this draft use case)
    # In a production app, we'd track sids to rooms
    pass

@socketio.on('change_spectator_id')
def handle_change_spec_id(req_data):
    if 'admin_id' not in session: return
    rid = req_data.get('room_id')
    new_id = req_data.get('new_id')
    if rid in rooms and new_id:
        rooms[rid]['auth']['spectator']['id'] = new_id
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
        emit('spec_id_changed', {'new_id': new_id}, to=rid)

@socketio.on('get_live_data')
def handle_get_live_data(req_data):
    rid = req_data.get('room_id')
    if rid in rooms:
        emit('live_data', {
            'spectator_count': live_spectators.get(rid, 0),
            'spectator_id': rooms[rid]['auth']['spectator']['id']
        })

@socketio.on('update_room_auth')
def handle_update_room_auth(req_data):
    if 'admin_id' not in session: return
    rid = req_data.get('room_id')
    auth_type = req_data.get('type') # 'team_a', 'team_b', 'spectator'
    new_id = req_data.get('id')
    new_pass = req_data.get('pass')
    
    if rid in rooms:
        if auth_type in ['team_a', 'team_b']:
            if new_id: rooms[rid]['auth'][auth_type]['id'] = new_id
            if new_pass: rooms[rid]['auth'][auth_type]['pass'] = new_pass
        elif auth_type == 'spectator':
            if new_id: rooms[rid]['auth'][auth_type]['id'] = new_id
        
        save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
        emit('room_auth_updated', {'room_id': rid, 'type': auth_type}, to=rid)
        emit('state_update', rooms[rid], to=rid)

@socketio.on('get_all_live_drafts')
def handle_get_all_live_drafts():
    if 'admin_id' not in session: return
    # Only return rooms that are not 'complete'
    live_rooms = {}
    for rid, rdata in rooms.items():
        if rdata.get('phase') != 'complete':
            # Create a shallow copy to add live spectator count for admin
            r_copy = rdata.copy()
            r_copy['live_spectators'] = live_spectators.get(rid, 0)
            live_rooms[rid] = r_copy
    emit('all_live_drafts', live_rooms)

def timer_loop():
    while True:
        eventlet.sleep(1)
        for rid in list(rooms.keys()):
            r = rooms[rid]
            if r.get('active') and r.get('phase') != 'complete':
                # Update timer
                elapsed = int(time.time() - r.get('last_tick', time.time()))
                r['timer'] = max(0, 60 - elapsed)
                
                # Check for timeout
                if r['timer'] <= 0:
                    # Switch turn on timeout
                    if r['phase'] == 'ban':
                        # If timeout during ban, just switch turn
                        r['current_team'] = 'B' if r['current_team'] == 'A' else 'A'
                        r['last_tick'] = time.time()
                        r['timer'] = 60
                        # Check if ban phase should end (if we wanted to skip a ban, but usually we just pass turn)
                        # For simplicity, we just pass the turn to the other team to ban
                    elif r['phase'] == 'pick':
                        # If timeout during pick, switch turn in sequence
                        _, needed = PICK_SEQUENCE[r['pick_sequence_index']]
                        # We don't increment picks_this_turn because they didn't pick
                        # But we should probably skip their turn if they timed out
                        # Move to next sequence index
                        r['pick_sequence_index'] += 1
                        r['picks_this_turn'] = 0
                        if r['pick_sequence_index'] >= len(PICK_SEQUENCE):
                            r['active'], r['phase'] = False, 'complete'
                        else:
                            r['current_team'], _ = PICK_SEQUENCE[r['pick_sequence_index']]
                            r['turn_number'] += 1
                        r['last_tick'] = time.time()
                        r['timer'] = 60
                    
                    save_data({'rooms': rooms, 'history': history, 'admins': sub_admins})
                
                socketio.emit('state_update', r, to=rid)

if __name__ == '__main__':
    eventlet.spawn(timer_loop)
    eventlet.spawn(auto_stop_loop)
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)