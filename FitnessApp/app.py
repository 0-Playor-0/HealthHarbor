import ast
import datetime
import json
import os
import random

import requests
from flask import (Flask, flash, jsonify, redirect, render_template,
                   request, session, url_for)
from flask_socketio import SocketIO, join_room, leave_room, send
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-only-change-me')
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['TEMPLATES_AUTO_RELOAD'] = True
socketio = SocketIO(app)

# Model endpoints. Unset = moderation disabled, chat still works.
TOXICITY_URL = os.environ.get('TOXICITY_URL')
FEELING_URL = os.environ.get('FEELING_URL')

USER_DATA_PATH = os.path.join('storage', 'userData.txt')

def load_user_data():
    """Read storage/userData.txt. Returns [] if missing or empty."""
    if not os.path.exists(USER_DATA_PATH):
        return []
    with open(USER_DATA_PATH) as f:
        content = f.read().strip()
    return ast.literal_eval(content) if content else []


def save_user_data(users_data):
    """Write storage/userData.txt, creating the directory if needed."""
    os.makedirs(os.path.dirname(USER_DATA_PATH), exist_ok=True)
    with open(USER_DATA_PATH, 'w') as f:
        f.write(str(users_data))


def check_model(endpoint, payload):
    """Return flag string, or None if clean / model unreachable.

    Fails open on purpose: if the model is down, messages still send.
    """
    if not endpoint:
        return None
    try:
        response = requests.post(endpoint, data=payload, timeout=3)
        if response.status_code != 200:
            return None
        for line in response.text.strip().strip('"').split('\\n'):
            if ':' in line:
                key, value = line.split(':', 1)
                if value.strip() == 'True':
                    return key.strip()
    except requests.RequestException:
        return None
    return None


def persist_points(username, points):
    """Write points back to users.txt so they survive a restart."""
    if not username:
        return
    users = get_users()
    if username in users:
        users[username]['points'] = str(points)
        update_users(users)

FOOD_CALORIES_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data', 'food_calories.json')
with open(FOOD_CALORIES_PATH) as f:
    food_calories = json.load(f)


existingChats = []

@app.route('/')
def index():
    if 'username' in session:
        username = session['username']
        quote = get_random_quote()
        greeting = get_greeting()
        posts = get_posts()
        users = get_users()
        total_calories = get_total_calories()
        step_count = get_total_steps()
        water_count = get_total_water()
        sleep_history = get_sleep_history()
        return render_template('index.html', quote=quote, greeting=greeting, username=username,
                               posts=posts, users=users, total_calories=total_calories,
                               step_count=step_count, water_count=water_count,
                               sleep_history=sleep_history)
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        users = get_users()
        if username in users and users[username]['password'] == password:
            session['username'] = username
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
            return redirect(url_for('login'))
    return render_template('login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if ':' in username or ':' in password:
            flash("Username and password can't contain ':'", 'error')
            return redirect(url_for('register'))
        users = get_users()
        if username in users:
            flash('Username already exists', 'error')
            return redirect(url_for('register'))
        else:
            save_user(username, password)
            flash('Account created, please log in', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/profile', methods=['GET', 'POST'])
def profile():
    if 'username' in session:
        username = session['username']
        users = get_users()
        if request.method == 'POST':
            age = request.form.get('age', '')
            location = request.form.get('location', '')
            weight = request.form.get('weight', '')
            height = request.form.get('height', '')
            goal = request.form.get('goal', '')
            activity = request.form.get('activity', '')
            points = users[username]['points']  
            users[username] = {
                'password': users[username]['password'],
                'age': age,
                'location': location,
                'weight': weight,
                'height': height,
                'goal': goal,
                'activity': activity,
                'points': points
            }
            with open('users.txt', 'w') as file:
                for user, data in users.items():
                    file.write(f"{user}:{data['password']}:{data['age']}:{data['location']}:{data['weight']}:{data['height']}:{data['goal']}:{data['activity']}:{data['points']}\n")
            session['profile'] = users[username]
            flash('Profile updated', 'success')
            return redirect(url_for('index'))
        else:
            user_info = users.get(username, {})
            session['profile'] = user_info
            return render_template('profile.html', user_info=user_info)
    return redirect(url_for('login'))


@app.route('/logout')
def logout():
    session.pop('username', None)
    session.pop('profile', None)
    return redirect(url_for('index'))



@app.route('/add_post', methods=['POST'])
def add_post():
    if 'username' in session:
        username = session['username']
        if 'image' in request.files:
            image_file = request.files['image']
            if image_file.filename != '':
                # Save image file
                filename = secure_filename(image_file.filename)
                image_file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
                # Save post data
                caption = request.form.get('caption', '')
                save_post(filename, caption, username)
    return redirect(url_for('index'))

def add_comment(post_index, comment):
    posts = get_posts()
    if post_index < len(posts):
        posts[post_index]['comments'].append(comment)
        update_posts(posts)

@app.route('/like_post/<int:post_index>', methods=['POST'])
def like_post(post_index):
    if 'username' in session:
        posts = get_posts()
        username = session['username']
        if post_index < len(posts):
            post = posts[post_index]
            if 'liked_posts' not in session:
                session['liked_posts'] = []
            if post_index not in session['liked_posts']:
                post['likes'] += 1
                session['liked_posts'].append(post_index)
                update_posts(posts)
        return redirect(url_for('index'))
    return redirect(url_for('login'))

@app.route('/comment_post/<int:post_index>', methods=['POST'])
def comment_post(post_index):
    if 'username' in session:
        comment = request.form.get('comment', '')
        if comment:
            add_comment(post_index, comment)
    return redirect(url_for('index'))

def update_posts(posts):
    with open('posts.txt', 'w') as file:
        for post in posts:
            comments = ','.join(post.get('comments', []))  
            file.write(f"{post['image'].split('/')[-1]}:{post['caption']}:{post['username']}:{post['likes']}:{comments}\n")

@app.route('/videos')
def search_videos():
    activity = request.args.get('activity')
    if not activity:
        return jsonify({'error': 'No activity provided'}), 400

    api_key = os.environ.get('YOUTUBE_API_KEY')
    if not api_key:
        return jsonify({'items': []})

    url = ('https://www.googleapis.com/youtube/v3/search'
           f'?q={activity} stock video&key={api_key}'
           '&part=snippet&type=video&maxResults=1')
    try:
        response = requests.get(url, timeout=5)
        if response.status_code != 200:
            return jsonify({'items': []})
        return jsonify(response.json())
    except (requests.RequestException, ValueError):
        return jsonify({'items': []})


@app.route('/add_food', methods=['POST'])
def add_food():
    if 'username' not in session:
        return redirect(url_for('login'))
    food_item = request.form['food_item']
    if food_item.lower() in food_calories:
        calories = food_calories[food_item.lower()]
        tracker_filename = f'tracker_{session["username"]}.txt'
        with open(tracker_filename, 'a') as tracker_file:
            tracker_file.write(f"Food:{food_item.capitalize()}:{calories}\n")
        flash(f'Logged {food_item.capitalize()} ({calories} kcal)', 'success')
    else:
        flash(f'"{food_item}" is not in our food database', 'error')
    return redirect(url_for('index'))

@app.route('/share_post/<int:post_index>', methods=['POST'])
def share_post(post_index):

    return redirect(url_for('index'))


@app.route('/sleep', methods=['GET', 'POST'])
def sleep():
    if 'username' not in session:
        return redirect(url_for('login'))
    username = session['username']
    if request.method == 'GET':
        return redirect(url_for('index'))

    sleep_start_str = request.form.get('sleep_start', '')
    sleep_end_str = request.form.get('sleep_end', '')
    if sleep_start_str and sleep_end_str:
        try:
            sleep_start = datetime.datetime.strptime(sleep_start_str, '%Y-%m-%dT%H:%M')
            sleep_end = datetime.datetime.strptime(sleep_end_str, '%Y-%m-%dT%H:%M')
            if sleep_end > sleep_start:
                sleep_duration = sleep_end - sleep_start
                hours, remainder = divmod(sleep_duration.seconds, 3600)
                minutes, _ = divmod(remainder, 60)
                total_hours = hours + (minutes / 60)
                points_earned = int(total_hours) * 10
                tracker_filename = f'tracker_{username}.txt'
                if not os.path.exists(tracker_filename):
                    with open(tracker_filename, 'w') as tracker_file:
                        tracker_file.write('Sleep tracker\n\n')
                with open(tracker_filename, 'a') as tracker_file:
                    tracker_file.write(f"{sleep_start.strftime('%Y-%m-%d %H:%M:%S')} - {sleep_end.strftime('%Y-%m-%d %H:%M:%S')} ({total_hours:.1f} hours)\n")
                users = get_users()
                users[username]['points'] = str(int(users[username]['points']) + points_earned)
                update_users(users)
                flash(f'Logged {total_hours:.1f} hours of sleep (+{points_earned} points)', 'success')
                return redirect(url_for('index'))
            else:
                flash('End time should be after start time', 'error')
        except ValueError:
            flash('Invalid date format', 'error')
    else:
        flash('Please provide both a start and end time', 'error')
    return redirect(url_for('index'))


@app.route('/add_water', methods=['POST'])
def add_water():
    if 'username' not in session:
        return redirect(url_for('login'))
    username = session['username']
    try:
        glasses = int(request.form.get('glasses', 1))
    except ValueError:
        glasses = 1
    glasses = max(1, min(glasses, 20))
    tracker_filename = f'tracker_{username}.txt'
    with open(tracker_filename, 'a') as tracker_file:
        tracker_file.write(f"Water:{glasses}\n")
    flash(f'Logged {glasses} glass(es) of water', 'success')
    return redirect(url_for('index'))


@app.route('/step_tracker', methods=['POST'])
def step_tracker():
    if 'username' not in session:
        return redirect(url_for('login'))
    username = session['username']
    try:
        steps = int(request.form.get('steps', 0))
    except ValueError:
        steps = 0
    if steps <= 0:
        flash('Enter a valid step count', 'error')
        return redirect(url_for('index'))
    tracker_filename = f'tracker_{username}.txt'
    with open(tracker_filename, 'a') as tracker_file:
        tracker_file.write(f"Steps:{steps}\n")
    users = get_users()
    if username in users:
        users[username]['points'] = str(int(users[username]['points']) + steps // 1000 * 10)
        update_users(users)
    flash(f'Logged {steps} steps', 'success')
    return redirect(url_for('index'))


rooms = {}
UserData = None

@app.route("/community", methods=["POST", "GET"])
def community():
    if 'username' not in session:
        return redirect(url_for('login'))

    UsersData = load_user_data()
    myUser = session['username']
    existsClient1 = False
    ClientUser = None

    if len(UsersData) > 0:
        for candidate in UsersData:
            if candidate['user'] == myUser:
                existsClient1 = True
                ClientUser = candidate
                break

    if request.method == "POST":
        chat_name = request.form.get('newChatName')
        chat_code = request.form.get('newChatCode')
        room = chat_name

        if room and room not in rooms:
            rooms[room] = {"members": 0, "messages": []}
            session['room'] = room

        currentChatName = request.form.get('chatName')
        memberName = request.form.get('memberName')
        Saved = None

        if len(UsersData) > 0:
            existsClient = False
            for ClientUser in UsersData:
                existsChat = False
                if ClientUser['user'] == myUser:
                    existsClient = True
                    if len(ClientUser['chat_spaces']) > 0:
                        for ChatSpaceOfUser in ClientUser['chat_spaces']:
                            if memberName is not None:
                                if (ChatSpaceOfUser['chat_name'] == currentChatName
                                        and memberName not in ChatSpaceOfUser['chat_members']):
                                    ChatSpaceOfUser['chat_members'].append(memberName)
                                    doesExist = False
                                    Saved = ChatSpaceOfUser

                                    if len(ChatSpaceOfUser['chat_members']) > 1:
                                        for ClientUserX in UsersData:
                                            if ClientUserX['user'] == memberName:
                                                if Saved is not None:
                                                    ClientUserX['chat_spaces'].append(Saved)
                                                doesExist = True
                                            elif (ClientUserX['user'] != myUser
                                                    and ClientUserX['user'] in ChatSpaceOfUser['chat_members']):
                                                for ChatSpaceOfUserX in ClientUserX['chat_spaces']:
                                                    if ChatSpaceOfUserX['chat_name'] == currentChatName:
                                                        ChatSpaceOfUserX['chat_members'] = ChatSpaceOfUser['chat_members']

                                    if not doesExist:
                                        ClientUserNew = {'user': memberName, 'chat_spaces': []}
                                        if Saved is not None:
                                            ClientUserNew['chat_spaces'].append(Saved)
                                        UsersData.append(ClientUserNew)

                                    save_user_data(UsersData)

                            if ChatSpaceOfUser['chat_name'] == chat_name:
                                existsChat = True

                    if not existsChat and chat_name is not None and chat_code is not None:
                        ChatSpaceOfUser = {
                            'chat_name': chat_name,
                            'chat_code': chat_code,
                            'chat_members': [myUser],
                        }
                        ClientUser['chat_spaces'].append(ChatSpaceOfUser)
                        save_user_data(UsersData)
                        return render_template("chat.html",
                                               existingChats=existingChats,
                                               userData=ClientUser['chat_spaces'])

                    return render_template("chat.html", userData=ClientUser['chat_spaces'])

            if not existsClient and chat_name is not None and chat_code is not None:
                ClientUser = {'user': myUser, 'chat_spaces': []}
                ClientUser['chat_spaces'].append({
                    'chat_name': chat_name,
                    'chat_code': chat_code,
                    'chat_members': [myUser],
                })
                UsersData.append(ClientUser)
                save_user_data(UsersData)
                return render_template("chat.html",
                                       existingChats=existingChats,
                                       userData=ClientUser['chat_spaces'])

            # Was falling through and returning None -> HTTP 500
            return render_template("chat.html", existingChats=existingChats)

        if chat_name is not None and chat_code is not None:
            ClientUser = {'user': myUser, 'chat_spaces': []}
            ClientUser['chat_spaces'].append({
                'chat_name': chat_name,
                'chat_code': chat_code,
                'chat_members': [myUser],
            })
            UsersData.append(ClientUser)
            save_user_data(UsersData)
            return render_template("chat.html",
                                   existingChats=existingChats,
                                   userData=ClientUser['chat_spaces'])

        return render_template("chat.html")

    if existsClient1 and ClientUser is not None:
        return render_template("chat.html", userData=ClientUser['chat_spaces'])
    return render_template("chat.html")
        
@app.route("/community/<room_name>")
def roomF(room_name):
    if 'username' not in session:
        return redirect(url_for('login'))

    room = str(room_name)
    session['room'] = room

    if room not in rooms:
        rooms[room] = {"members": 0, "messages": []}

    return render_template("room.html",
                           room_name=room,
                           code=room,
                           messages=rooms[room]["messages"],
                           name=session['username'])


@app.route('/leaderboard')
def leaderboard():
    if 'username' not in session:
        return redirect(url_for('login'))

    users = get_users()
    sorted_users = sorted(users.items(),
                          key=lambda x: int(x[1]['points']),
                          reverse=True)
    leaderboard_data = [
        {'username': username, 'points': info['points']}
        for username, info in sorted_users
    ]

    position = None
    for index, entry in enumerate(leaderboard_data):
        if entry['username'] == session['username']:
            position = index + 1
            break

    return render_template('leaderboard.html',
                           leaderboard=leaderboard_data,
                           position=position)

'''
@app.route('/step_tracker', methods=['POST'])
def step_tracker():
    step_count = get_step_count()
    return step_count
'''

#Extra Code for API's and easy access ---------------------------------------------------------------------------->

def get_users():
    with open('users.txt', 'r') as file:
        users = {}
        for line in file.readlines():
            user_data = line.strip().split(':')
            if len(user_data) >= 9:
                username = user_data[0]
                password = user_data[1]
                age = user_data[2]
                location = user_data[3]
                weight = user_data[4]
                height = user_data[5]
                goal = user_data[6]
                activity = user_data[7]
                points = user_data[8]
                user_info = {
                    'password': password,
                    'age': age,
                    'location': location,
                    'weight': weight,
                    'height': height,
                    'goal': goal,
                    'activity': activity,
                    'points': points
                }
                users[username] = user_info
        return users
    
def save_user(username, password, age='', location='', weight='', height='', goal='', activity='', points='0'):
    tracker_filename = f'tracker_{username}.txt'
    if not os.path.exists(tracker_filename):
        with open(tracker_filename, 'w') as tracker_file:
            tracker_file.write('Sleep tracker\n\n')
    with open('users.txt', 'a') as file:
        file.write(f'{username}:{password}:{age}:{location}:{weight}:{height}:{goal}:{activity}:{points}\n')

def update_users(users):
    with open('users.txt', 'w') as file:
        for username, data in users.items():
            file.write(f"{username}:{data['password']}:{data['age']}:{data['location']}:{data['weight']}:{data['height']}:{data['goal']}:{data['activity']}:{data['points']}\n")

FALLBACK_QUOTES = [
    "The only bad workout is the one that didn't happen.",
    "Take care of your body. It's the only place you have to live.",
    "Small steps every day add up to big results.",
]

def get_random_quote():
    """Fetch a motivational quote. Falls back to a local list if unavailable."""
    try:
        response = requests.get('https://api.quotable.io/random', timeout=3)
        if response.status_code == 200:
            return response.json()['content']
    except (requests.RequestException, KeyError, ValueError):
        pass
    return random.choice(FALLBACK_QUOTES)

def get_greeting():
  current_time = datetime.datetime.now()
  print(current_time)
  if current_time.hour < 12:
      return 'Good morning'
  elif 12 <= current_time.hour < 18:
      return 'Good afternoon'
  else:
      return 'Good evening'
  

def get_posts():
    posts = []
    if os.path.exists('posts.txt'):
        with open('posts.txt', 'r') as file:
            for line in reversed(file.readlines()): 
                post_data = line.strip().split(':')
                if len(post_data) >= 4:  
                    post = {
                        'image': url_for('static', filename='uploads/' + post_data[0]),
                        'caption': post_data[1],
                        'username': post_data[2],
                        'likes': int(post_data[3]),
                        'index': len(posts),
                        'comments': post_data[4].split(',')
                    }
                    posts.append(post)
    return posts

def save_post(image_filename, caption, username):
    with open('posts.txt', 'a') as file:
        file.write(f'{image_filename}:{caption}:{username}:0:\n')



def get_total_calories():
    tracker_filename = f'tracker_{session["username"]}.txt'
    total_calories = 0
    with open(tracker_filename, 'r') as tracker_file:
        for line in tracker_file:
            parts = line.strip().split(':')
            if len(parts) == 3 and parts[0] == 'Food':
                try:
                    calories = int(parts[2])
                    total_calories += calories
                except ValueError:
                    pass
    return total_calories   


def get_total_steps():
    tracker_filename = f'tracker_{session["username"]}.txt'
    total_steps = 0
    with open(tracker_filename, 'r') as tracker_file:
        for line in tracker_file:
            parts = line.strip().split(':')
            if len(parts) == 2 and parts[0] == 'Steps':
                try:
                    steps = int(parts[1])
                    total_steps += steps
                except ValueError:
                    pass
    return total_steps


def get_total_water():
    tracker_filename = f'tracker_{session["username"]}.txt'
    total_water = 0
    with open(tracker_filename, 'r') as tracker_file:
        for line in tracker_file:
            parts = line.strip().split(':')
            if len(parts) == 2 and parts[0] == 'Water':
                try:
                    total_water += int(parts[1])
                except ValueError:
                    pass
    return total_water


def get_sleep_history(limit=5):
    """Most recent sleep log lines for the current user, newest first."""
    tracker_filename = f'tracker_{session["username"]}.txt'
    if not os.path.exists(tracker_filename):
        return []
    entries = []
    with open(tracker_filename, 'r') as tracker_file:
        for line in tracker_file:
            line = line.strip()
            if ' - ' in line and line.endswith('hours)'):
                entries.append(line)
    return list(reversed(entries))[:limit]


@socketio.on("message")
def message(data):
    if 'message' not in data:
        return

    room = session.get('room')
    if room not in rooms:
        return

    username = session.get('username')
    users = get_users()
    if username in users:
        session['points'] = int(users[username]['points'])
    session.setdefault('points', 0)
    session['feeling'] = "okay"

    text = data.get("message", "")
    payload = json.dumps({'StringInput': str(text)})

    # --- Toxicity check: censor before broadcast ---
    flag = check_model(TOXICITY_URL, payload)
    if flag:
        content = {
            "name": "",
            "message": f"This message has been censored due to being {flag}.",
        }
    else:
        content = {"name": username or "", "message": text}

    send(content, to=room)
    rooms[room]["messages"].append(content)

    # --- Sentiment check: Fitbot only speaks when something is detected ---
    feeling_flag = check_model(FEELING_URL, payload)
    feeling_content = {}

    if feeling_flag is None:
        session['points'] += 5
        session['feeling'] = "Ok"
    else:
        session['feeling'] = feeling_flag
        display = ("negative" if feeling_flag == "liwc_negative_emotion"
                   else feeling_flag)
        feeling_content = {
            "name": "Fitbot",
            "message": (f"Hey! Are you feeling alright, {username}? "
                        f"We noticed you're feeling {display}. "
                        f"Would you like to talk about it?"),
        }

    if feeling_content:
        send(feeling_content, to=room)
        rooms[room]["messages"].append(feeling_content)

    persist_points(username, session['points'])


@socketio.on("connect")
def connect(auth):
    if 'room' not in session:
        # Handle the case where 'room' key is not set in the session
        # Log an error or return an error response
        return

    room = session['room']
    name = session.get('username')
    if not room or not name:
        return
    if room not in rooms:
        leave_room(room)
        return
    
    join_room(room)
    send({"name": name, "message": "has entered the room"}, to=room)
    rooms[room]["members"] += 1
    print(f"{name} joined room {room}")

@socketio.on("disconnect")
def disconnect():
    room = session['room']
    name = session['username']
    leave_room(room)

    if room in rooms:
        rooms[room]["members"] -= 1
        if rooms[room]["members"] <= 0:
            del rooms[room]
    
    send({"name": name, "message": "has left the room"}, to=room)
    print(f"{name} has left the room {room}")

if __name__ == '__main__':
    socketio.run(app, allow_unsafe_werkzeug=True)
