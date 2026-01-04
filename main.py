from flask import Flask, render_template_string, request, redirect, session
from flask_socketio import SocketIO, emit, join_room, leave_room
import random

app = Flask(__name__)
app.secret_key = "ai-debateer-tri"
socketio = SocketIO(app, cors_allowed_origins="*")

# ====== USERS ======
users = {
    "rushith@debateacademy.com": {"password": "Rushith@123", "role": "owner", "status": "active"}
}

motions = [
    "This house believes AI should be banned in schools",
    "This house would make voting compulsory",
    "This house believes social media does more harm than good",
    "This house supports universal basic income"
]

debate = {"active": False, "motion": None, "room": "debate_room", "participants": []}

# ====== LOGIN ======
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]
        user = users.get(email)
        if not user or user["password"] != password:
            return "Invalid login"
        if user["status"] != "active":
            return "Banned user"
        session["user"] = email
        return redirect("/dashboard")

    return render_template_string("""
    <h2>AI Debateer Tri Login</h2>
    <form method="post">
        Email: <input name="email"><br><br>
        Password: <input type="password" name="password"><br><br>
        <button>Login</button>
    </form>
    """)

# ====== DASHBOARD ======
@app.route("/dashboard")
def dashboard():
    if "user" not in session:
        return redirect("/")
    email = session["user"]
    role = users[email]["role"]
    return render_template_string("""
    <h2>Welcome {{email}} ({{role}})</h2>
    <a href="/create-debate">Create Debate</a><br>
    <a href="/debate-room">Join Debate Room</a><br>
    {% if role=="owner" %}<a href="/admin">Admin Panel</a><br>{% endif %}
    <a href="/logout">Logout</a>
    """, email=email, role=role)

# ====== CREATE DEBATE ======
@app.route("/create-debate", methods=["GET", "POST"])
def create_debate():
    if "user" not in session:
        return redirect("/")
    if request.method == "POST":
        motion = request.form.get("motion")
        if not motion:
            motion = random.choice(motions)
        debate["active"] = True
        debate["motion"] = motion
        debate["participants"] = []
        return redirect("/debate-room")
    return render_template_string("""
    <h2>Create Debate</h2>
    <form method="post">
        Motion (optional):<br>
        <input name="motion"><br><br>
        <button>Create</button>
    </form>
    """)

# ====== DEBATE ROOM ======
@app.route("/debate-room")
def debate_room():
    if not debate["active"]:
        return "No active debate. Create one first."
    return render_template_string("""
    <h2>Debate Room</h2>
    <b>Motion:</b> {{motion}}<br><br>
    <video id="localVideo" autoplay muted playsinline width="300"></video>
    <video id="remoteVideo" autoplay playsinline width="300"></video>
    <br><br>
    <a href="/dashboard">Back</a>

<script src="https://cdn.socket.io/4.6.1/socket.io.min.js"></script>
<script>
const socket = io();
const localVideo = document.getElementById("localVideo");
const remoteVideo = document.getElementById("remoteVideo");
let pc;
const room = "{{room}}";

async function init() {
    const stream = await navigator.mediaDevices.getUserMedia({ video:true, audio:true });
    localVideo.srcObject = stream;

    pc = new RTCPeerConnection();
    stream.getTracks().forEach(track => pc.addTrack(track, stream));

    pc.ontrack = e => { remoteVideo.srcObject = e.streams[0]; }

    socket.emit('join', room);

    socket.on('offer', async (data) => {
        await pc.setRemoteDescription(data);
        const answer = await pc.createAnswer();
        await pc.setLocalDescription(answer);
        socket.emit('answer', {sdp: answer, room: room});
    });

    socket.on('answer', async (data) => {
        await pc.setRemoteDescription(data.sdp);
    });

    socket.on('ice-candidate', async (data) => {
        try { await pc.addIceCandidate(data.candidate); } catch(e){console.log(e);}
    });

    pc.onicecandidate = event => {
        if(event.candidate){
            socket.emit('ice-candidate', {candidate:event.candidate, room: room});
        }
    };
}

init();
</script>
    """, motion=debate["motion"], room=debate["room"])

# ====== SOCKET.IO EVENTS ======
@socketio.on("join")
def handle_join(room):
    join_room(room)
    emit("joined", {"msg":"User joined"}, room=room)

@socketio.on("offer")
def handle_offer(data):
    emit("offer", data, room=debate["room"], include_self=False)

@socketio.on("answer")
def handle_answer(data):
    emit("answer", data, room=debate["room"], include_self=False)

@socketio.on("ice-candidate")
def handle_candidate(data):
    emit("ice-candidate", data, room=debate["room"], include_self=False)

# ====== ADMIN PANEL ======
@app.route("/admin", methods=["GET", "POST"])
def admin():
    if "user" not in session or users[session["user"]]["role"] != "owner":
        return "Unauthorized"
    if request.method=="POST":
        target = request.form["email"]
        action = request.form["action"]
        if target in users:
            users[target]["status"] = action
    return render_template_string("""
    <h2>Admin Panel</h2>
    <form method="post">
        Email: <input name="email"><br>
        Action: 
        <select name="action">
            <option value="active">Unban</option>
            <option value="banned">Ban</option>
        </select><br><br>
        <button>Apply</button>
    </form>
    <h3>All Users</h3>
    <ul>
    {% for u,v in users.items() %}
        <li>{{u}} - {{v.role}} - {{v.status}}</li>
    {% endfor %}
    </ul>
    <a href="/dashboard">Back</a>
    """, users=users)

# ====== LOGOUT ======
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")

# ====== RUN ======
if __name__=="__main__":
    socketio.run(app, debug=True)
