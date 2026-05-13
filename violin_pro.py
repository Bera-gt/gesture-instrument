import cv2
import mediapipe as mp
import numpy as np
import fluidsynth
from collections import deque

SOUNDFONT = "FluidR3_GM.sf2"
CHANNEL = 0

MIDI_LOW = 48
MIDI_HIGH = 84
C_MAJOR = {0, 2, 4, 5, 7, 9, 11}

INSTRUMENTS = {
    1: ("Violin", 40),
    2: ("Cello",  42),
    3: ("Flute",  73),
    4: ("Guitar", 24),
    5: ("Piano",   0),
}

FINGERTIPS = [4, 8, 12, 16, 20]
STABLE_FRAMES = 3

def snap_c_major(midi):
    midi = int(round(midi))
    for delta in range(12):
        for s in (-delta, delta):
            n = midi + s
            if n % 12 in C_MAJOR:
                return max(MIDI_LOW, min(MIDI_HIGH, n))
    return midi

def scale_chord(root, count):
    notes_above = []
    n = root
    while n <= 127 and len(notes_above) < 9:
        if n % 12 in C_MAJOR:
            notes_above.append(n)
        n += 1
    indices = [0, 2, 4, 6, 8][:count]
    return [notes_above[i] for i in indices if i < len(notes_above)]

def extended_fingers(lm):
    tips  = [4, 8, 12, 16, 20]
    bases = [2, 6, 10, 14, 18]      # thumb: MCP (2) not IP — bigger swing
    thresholds = [1.05, 1.25, 1.25, 1.25, 1.25]   # looser for thumb
    wrist = lm.landmark[0]
    out = []
    for tip, base, thr in zip(tips, bases, thresholds):
        t, p = lm.landmark[tip], lm.landmark[base]
        d_tip = ((t.x - wrist.x) ** 2 + (t.y - wrist.y) ** 2) ** 0.5
        d_base = ((p.x - wrist.x) ** 2 + (p.y - wrist.y) ** 2) ** 0.5
        out.append(d_tip > d_base * thr)
    return out

def count_extended_fingers(lm):
    return max(1, sum(extended_fingers(lm)))

def draw_fingertips(frame, lm, w, h, is_left):
    for tip in FINGERTIPS:
        p = lm.landmark[tip]
        x, y = int(p.x * w), int(p.y * h)
        if tip == 8 and is_left:
            cv2.circle(frame, (x, y), 14, (0, 255, 0), -1)
            cv2.circle(frame, (x, y), 18, (255, 255, 255), 2)
        else:
            cv2.circle(frame, (x, y), 8, (255, 0, 0), -1)

fs = fluidsynth.Synth()
fs.start(driver="dsound")
sfid = fs.sfload(SOUNDFONT)

current_program = 40
fs.program_select(CHANNEL, sfid, 0, current_program)
fs.cc(CHANNEL, 65, 127)
fs.cc(CHANNEL, 5, 40)

current_chord = []
current_volume = 0
current_root = None
pending_chord = []
pending_count = 0

left_y_smooth = None
left_y_hist = deque(maxlen=20)

mp_hands = mp.solutions.hands
mp_draw = mp.solutions.drawing_utils
hands = mp_hands.Hands(
    max_num_hands=2,
    min_detection_confidence=0.85,
    min_tracking_confidence=0.7,
)
cap = cv2.VideoCapture(0)

def all_notes_off():
    global current_chord
    for n in current_chord:
        fs.noteoff(CHANNEL, n)
    current_chord = []

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frame = cv2.flip(frame, 1)
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = hands.process(rgb)

        left_lm, right_lm = None, None
        if results.multi_hand_landmarks:
            for lm, hd in zip(results.multi_hand_landmarks, results.multi_handedness):
                label = hd.classification[0].label
                if label == "Left":
                    left_lm = lm
                else:
                    right_lm = lm
                mp_draw.draw_landmarks(frame, lm, mp_hands.HAND_CONNECTIONS)
                draw_fingertips(frame, lm, w, h, is_left=(label == "Left"))

        if right_lm is not None:
            fingers_r = count_extended_fingers(right_lm)
            name, program = INSTRUMENTS[fingers_r]
            if program != current_program:
                all_notes_off()
                fs.program_select(CHANNEL, sfid, 0, program)
                fs.cc(CHANNEL, 65, 127)
                fs.cc(CHANNEL, 5, 40)
                current_program = program
        else:
            name = "—"

        right_y = right_lm.landmark[8].y if right_lm is not None else None
        new_vol = int(np.clip((1.0 - right_y) * 127, 0, 127)) if right_y is not None else 0
        if new_vol != current_volume:
            fs.cc(CHANNEL, 7, new_vol)
            current_volume = new_vol

        index_up = False
        if left_lm is not None and current_volume > 0:
            raw_y = left_lm.landmark[8].y
            if left_y_smooth is None:
                left_y_smooth = raw_y
            left_y_smooth = 0.7 * left_y_smooth + 0.3 * raw_y
            left_y = left_y_smooth
            left_y_hist.append(left_y)

            ext_l = extended_fingers(left_lm)
            index_up = ext_l[1]
            chord_size = max(1, sum(ext_l))

            if not index_up:
                if current_chord:
                    for n in current_chord:
                        fs.noteoff(CHANNEL, n)
                    current_chord = []
                    current_root = None
                pending_chord = []
                pending_count = 0
            else:
                raw = MIDI_LOW + (1.0 - left_y) * (MIDI_HIGH - MIDI_LOW)
                root = snap_c_major(raw)
                chord = scale_chord(root, chord_size)

                if chord == pending_chord:
                    pending_count += 1
                else:
                    pending_chord = chord
                    pending_count = 1
                if pending_count >= STABLE_FRAMES and chord != current_chord:
                    for n in current_chord:
                        if n not in chord:
                            fs.noteoff(CHANNEL, n)
                    for n in chord:
                        if n not in current_chord:
                            fs.noteon(CHANNEL, n, 100)
                    current_chord = chord
                    current_root = root

            if len(left_y_hist) >= 10:
                wobble = float(np.std(np.diff(list(left_y_hist))))
                vib = int(np.clip(wobble * 4000, 0, 127))
                fs.cc(CHANNEL, 1, vib)
        else:
            left_y_hist.clear()
            left_y_smooth = None
            pending_chord = []
            pending_count = 0
            all_notes_off()
            current_root = None
            fs.cc(CHANNEL, 1, 0)

        for midi in range(MIDI_LOW, MIDI_HIGH + 1):
            if midi % 12 not in C_MAJOR:
                continue
            y_norm = 1.0 - (midi - MIDI_LOW) / (MIDI_HIGH - MIDI_LOW)
            y_px = int(y_norm * h)
            colour = (0, 180, 0) if midi % 12 == 0 else (0, 80, 0)
            cv2.line(frame, (0, y_px), (w, y_px), colour, 1)

        info = f"{name} | root={current_root} chord={current_chord} vol={current_volume}"
        cv2.putText(frame, info, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        status = "PLAY" if index_up else "MUTED"
        cv2.putText(frame, status, (10, h - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                    (0, 255, 0) if index_up else (200, 200, 200), 2)

        cv2.imshow("Violin Pro", frame)
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
finally:
    all_notes_off()
    fs.delete()
    cap.release()
    cv2.destroyAllWindows()