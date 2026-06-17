import os

os.environ["VOSK_LOG_LEVEL"] = "-1"
from PIL import Image, ImageDraw, ImageFont
import numpy as np
from moviepy.video.VideoClip import ImageClip
from proglog import ProgressBarLogger

# ---------------- SILENT LOGGER ----------------
class SilentLogger(ProgressBarLogger):
    def callback(self, **changes):
        pass


silent_logger = SilentLogger()

# ---------------- SMART HIGHLIGHT ----------------
def should_highlight(word):

    word = word.lower().strip()

    highlight_words = [
        "crazy",
        "insane",
        "destroyed",
        "million",
        "secret",
        "viral",
        "money",
        "bro",
        "wait",
        "what",
        "dangerous",
        "warning",
        "shocking",
        "truth",
        "exposed",
        "fire",
        "killed",
        "best",
        "worst",
        "wow",
    ]

    if word in highlight_words:
        return True

    if len(word) >= 8:
        return True

    return False


# ---------------- REAL TIMED SUBTITLES ----------------
def create_subtitle_clips(words_data):

    subtitle_clips = []

    if len(words_data) == 0:
        return subtitle_clips

    chunk_size = 3

    grouped = []

    for i in range(0, len(words_data), chunk_size):

        group = words_data[i:i + chunk_size]

        grouped.append(group)

    for group in grouped:

        group_words = [
            w["word"]
            for w in group
        ]

        # ---------------- SMART WRAPPING ----------------

        max_chars_per_line = 18

        lines = []

        current_line = ""

        for word in group_words:

            test_line = (
                current_line + " " + word
            ).strip()

            if len(test_line) <= max_chars_per_line:

                current_line = test_line

            else:

                lines.append(
                    current_line
                )

                current_line = word

        if current_line != "":
            lines.append(current_line)

        start_time = group[0]["start"]

        end_time = group[-1]["end"]

        duration = end_time - start_time
        # Capped at 3.5s to prevent subtitles from cutting off prematurely during normal speech
        duration = min(duration, 3.5)

        if duration <= 0:
            continue

        img = Image.new(
            "RGBA",
            (720, 260),
            (0, 0, 0, 0),
        )

        draw = ImageDraw.Draw(img)

        # ---------------- STYLE SYSTEM ----------------
        # Use custom subtitle font size from UI slider
        font_size = SUBTITLE_FONT_SIZE

        try:

            font = ImageFont.truetype(
                "assets/fonts/Montserrat-ExtraBold.ttf",
                font_size,
            )

        except:

            font = ImageFont.load_default()

        y = 80

        line_y = y

        for line in lines:

            line_words = line.split()

            word_sizes = []

            total_width = 0

            for word in line_words:

                bbox = draw.textbbox(
                    (0, 0),
                    word,
                    font=font,
                )

                width = bbox[2] - bbox[0]

                word_sizes.append(width)

                total_width += width + 20

            total_width -= 20

            line_x = (
                720 - total_width
            ) / 2
            if SUBTITLE_BACKGROUND:

                rect_padding_x = 30
                rect_padding_y = 10

                rect_x1 = line_x - rect_padding_x

                rect_y1 = line_y - rect_padding_y + 6

                rect_x2 = (
                    line_x
                    + total_width
                    + rect_padding_x
                )

                rect_y2 = (
                    line_y
                    + 70
                    + rect_padding_y
                )

                draw.rounded_rectangle(
                    (
                        rect_x1,
                        rect_y1,
                        rect_x2,
                        rect_y2,
                    ),
                    radius=24,
                    fill=(0, 0, 0, 180),
                )
            for idx, word in enumerate(line_words):

                bbox = draw.textbbox(
                    (0, 0),
                    word,
                    font=font,
                )

                # stroke
                stroke_size = 4

                for dx in range(
                    -stroke_size,
                    stroke_size + 1
                ):
                    for dy in range(
                        -stroke_size,
                        stroke_size + 1
                    ):

                        draw.text(
                            (
                                line_x + dx,
                                line_y + dy,
                            ),
                            word,
                            font=font,
                            fill=(10, 10, 10),
                        )

                word_color = (255, 255, 255)

                if should_highlight(word):

                    if SUBTITLE_STYLE == "MrBeast":

                        word_color = (
                            255,
                            255,
                            0,
                        )

                    elif SUBTITLE_STYLE == "TikTok":

                        word_color = (
                            0,
                            255,
                            180,
                        )

                    else:

                        word_color = (
                            255,
                            220,
                            0,
                        )

                display_word = word

                

                draw.text(
                    (
                        line_x,
                        line_y + 2,
                    ),
                    display_word,
                    font=font,
                    fill=word_color,
                )

                line_x += (
                    word_sizes[idx]
                    + 20
                )

            line_y += 95

        np_img = np.array(img)

        txt_clip = (
            ImageClip(np_img)
            .set_start(start_time)
            .set_end(start_time + duration)
            .set_duration(duration)
            .set_position(
                 ("center", 900 if VIDEO_MODE == "Square Focus" else 880)
            )
        )

        subtitle_clips.append(txt_clip)

    return subtitle_clips


from moviepy.editor import (
    VideoFileClip,
    CompositeVideoClip,
    ImageClip,
    ColorClip,
    VideoClip,
)
import os
import shutil
import random
from concurrent.futures import ThreadPoolExecutor
from pydub import AudioSegment
from faster_whisper import WhisperModel
import cv2
import mediapipe as mp
import subprocess

# Safe Whisper Initialization with Dynamic CPU/GPU CUDA Detection
whisper_device = "cpu"
whisper_compute_type = "int8"
try:
    import torch
    if torch.cuda.is_available():
        whisper_device = "cuda"
        whisper_compute_type = "float16"
except:
    pass

whisper_model = WhisperModel("tiny", device=whisper_device, compute_type=whisper_compute_type)

INPUT_VIDEO = None
LOG_CALLBACK = None
PROGRESS_CALLBACK = None
OUTPUT_DIR = "clips"
TEMP_DIR = "temp"
os.makedirs(TEMP_DIR, exist_ok=True)

TRANSCRIPT_CACHE = []
AUDIO_CACHE = None
AUDIO_CACHE_START = 0
SUBTITLE_STYLE = "TikTok"
SUBTITLE_BACKGROUND = True
SUBTITLE_FONT_SIZE = 58
VIDEO_MODE = "Vertical"
LOGO_PATH = None
LOGO_POSITION = "Top Right"

LOGO_SIZE = 120
LOGO_X = 570
LOGO_Y = 80
QUALITY_MODE = "Fast"
CUSTOM_TITLES = []

mp_face = mp.solutions.face_detection

face_detector = mp_face.FaceDetection(
    model_selection=0,
    min_detection_confidence=0.5,
)


def log(message):

    print(message)

    if LOG_CALLBACK:
        LOG_CALLBACK(message)

def set_progress(value):

    if PROGRESS_CALLBACK:

        PROGRESS_CALLBACK(value)

# ---------------- TRANSCRIBE FULL VIDEO ----------------
def transcribe_range(
    video_path,
    start_time,
    end_time,
):

    global TRANSCRIPT_CACHE

    log(
        "Transcribing selected range only..."
    )

    temp_audio = os.path.join(
        TEMP_DIR,
        "range_transcript.wav"
    )

    video = VideoFileClip(video_path)

    clip = video.subclip(
        start_time,
        end_time,
    )

    if clip.audio is None:
        clip.close()
        video.close()
        raise ValueError("The selected video does not contain an audio track. AI Viral Clipper requires audio/speech.")

    clip.audio.write_audiofile(
        temp_audio,
        verbose=False,
        logger=silent_logger,
    )

    segments, info = whisper_model.transcribe(
        temp_audio,
        word_timestamps=True,
    )

    words = []

    for segment in segments:

        for word in segment.words:

            words.append(
                {
                    "word": word.word,

                    # convert back to GLOBAL video time
                    "start": (
                        word.start
                        + start_time
                    ),

                    "end": (
                        word.end
                        + start_time
                    ),
                }
            )

    TRANSCRIPT_CACHE = words

    clip.close()
    video.close()

    try:
        os.remove(temp_audio)
    except:
        pass

    log(
        f"Cached {len(words)} words"
    )

# ---------------- CACHE AUDIO ----------------
def cache_range_audio(
    video_path,
    start_time,
    end_time,
):

    global AUDIO_CACHE
    global AUDIO_CACHE_START

    log(
        "Caching range audio..."
    )

    temp_audio = os.path.join(
        TEMP_DIR,
        "range_audio.wav"
    )

    video = VideoFileClip(video_path)

    clip = video.subclip(
        start_time,
        end_time,
    )

    if clip.audio is None:
        clip.close()
        video.close()
        raise ValueError("The selected video does not contain an audio track. AI Viral Clipper requires audio/speech.")

    clip.audio.write_audiofile(
        temp_audio,
        verbose=False,
        logger=silent_logger,
    )

    AUDIO_CACHE = AudioSegment.from_file(
        temp_audio
    )

    AUDIO_CACHE_START = start_time

    clip.close()
    video.close()

    try:
        os.remove(temp_audio)
    except:
        pass
# ---------------- GET SUBTITLES FROM CACHE ----------------
def get_subtitles_from_cache(start, end):

    results = []

    for word in TRANSCRIPT_CACHE:

        if (
            word["start"] >= start
            and word["end"] <= end
        ):

            results.append(
                {
                    "word": word["word"],

                    # convert to LOCAL clip time
                    "start": (
                        word["start"] - start
                    ),

                    "end": (
                        word["end"] - start
                    ),
                }
            )

    return results

# ---------------- EMOJI ----------------
# ---------------- AUTO EMOJI ----------------
def get_word_emoji(word):

    emoji_map = {

        "money": "💰",
        "rich": "💸",
        "million": "💵",

        "fire": "🔥",
        "crazy": "🤯",
        "insane": "😱",
        "danger": "⚠️",
        "warning": "🚨",

        "love": "❤️",
        "win": "🏆",
        "winner": "🥇",

        "viral": "🚀",
        "secret": "🤫",
        "shocking": "😳",

        "destroyed": "💀",
        "dead": "☠️",

        "best": "👑",
        "worst": "🤡",
    }

    return emoji_map.get(
        word.lower(),
        "",
    )


# ---------------- TITLE ----------------
def generate_title(text):

    import re

    text = text.lower()

    text = re.sub(
        r'[\\/*?:"<>|]',
        '',
        text
    )

    text = re.sub(
        r'[^a-zA-Z0-9_ ]',
        '',
        text
    )

    words = text.split()

    title = "_".join(words[:5])

    return title[:40]

# ---------------- HOOK DETECTION ----------------
def calculate_hook_score(start, end):

    hook_words = [
        "wait",
        "what",
        "bro",
        "crazy",
        "insane",
        "secret",
        "warning",
        "watch",
        "viral",
        "million",
        "dangerous",
        "shocking",
        "truth",
        "exposed",
        "unbelievable",
        "no way",
        "listen",
        "look",
        "fire",
        "destroyed",
    ]

    score = 0

    for word in TRANSCRIPT_CACHE:

        if (
            word["start"] >= start
            and word["end"] <= end
        ):

            text = word["word"].lower()

            for hook in hook_words:

                if hook in text:

                    score += 2

    return score
# ---------------- QUESTION SCORE ----------------
def calculate_question_score(start, end):

    question_words = [
        "why",
        "what",
        "how",
        "when",
        "who",
        "do",
        "did",
        "have",
        "ever",
        "can",
        "could",
    ]

    score = 0

    for word in TRANSCRIPT_CACHE:

        if (
            word["start"] >= start
            and word["end"] <= end
        ):

            text = word["word"].lower()

            if text in question_words:

                score += 1.5

    return score
    
# ---------------- FIND SMART MOMENTS ----------------
def find_smart_moments():

    candidates = []

    hook_words = [
        "wait",
        "what",
        "crazy",
        "insane",
        "secret",
        "warning",
        "viral",
        "million",
        "truth",
        "exposed",
        "listen",
        "look",
        "destroyed",
    ]

    for i, word in enumerate(TRANSCRIPT_CACHE):

        text = word["word"].lower()

        matched = False

        for hook in hook_words:

            if hook in text:

                matched = True
                break

        if not matched:
            continue

        center_time = word["start"]

        clip_start = max(
            0,
            center_time - random.randint(5, 10)
        )

        clip_end = center_time + random.randint(18, 30)

        candidates.append({
            "real_start": clip_start,
            "real_end": clip_end,
        })

    return candidates
# ---------------- ADJUST CLIP BOUNDARIES ----------------
def adjust_clip_boundaries(start, end):

    adjusted_start = start
    adjusted_end = end

    nearby_before = []

    nearby_after = []

    for word in TRANSCRIPT_CACHE:

        if start - 6 <= word["start"] <= start:
            nearby_before.append(word)

        if end <= word["end"] <= end + 6:
            nearby_after.append(word)

    if len(nearby_before) > 0:
        adjusted_start = nearby_before[0]["start"]

    if len(nearby_after) > 0:
        adjusted_end = nearby_after[-1]["end"]

    duration = adjusted_end - adjusted_start

    if duration < 20:
        adjusted_end += 5

    if duration > 50:
        adjusted_end = adjusted_start + 50

    return adjusted_start, adjusted_end
    
# ---------------- SCORE CANDIDATE ----------------
def score_candidate(candidate):

    try:

        local_start_ms = int(
            (
                candidate["real_start"]
                - AUDIO_CACHE_START
            ) * 1000
        )

        local_end_ms = int(
            (
                candidate["real_end"]
                - AUDIO_CACHE_START
            ) * 1000
        )

        seg_audio = AUDIO_CACHE[
            local_start_ms:local_end_ms
        ]

        if len(seg_audio) < 1000:
            return None

        loudness = seg_audio.dBFS

        peak = seg_audio.max

        duration = (
            candidate["real_end"]
            - candidate["real_start"]
        )

        duration_score = (
            1 - abs(duration - 35) / 35
        )

        samples = np.array(
            seg_audio.get_array_of_samples()
        )

        activity = np.std(samples)
        hook_score = calculate_hook_score(
            candidate["real_start"],
            candidate["real_end"],
        )
        question_score = calculate_question_score(
            candidate["real_start"],
            candidate["real_end"],
        )
        silence_score = calculate_silence_score(
            candidate["real_start"],
            candidate["real_end"],
        )
        emotional_burst_score = calculate_emotional_burst_score(
            candidate["real_start"],
            candidate["real_end"],
        )

        final_score = (
            (peak * 0.02)
            + (activity * 0.003)
            + (hook_score * 4)
            + (question_score * 5)
            + (silence_score * 2)
            + (emotional_burst_score * 3)
            + (duration_score * 5)
            - (abs(loudness) * 0.3)
        )

        candidate["score"] = final_score

        return candidate

    except:

        return None
        
# ---------------- EMOTIONAL BURST SCORE ----------------
def calculate_emotional_burst_score(start, end):

    try:

        local_start_ms = int(
            (
                start - AUDIO_CACHE_START
            ) * 1000
        )

        local_end_ms = int(
            (
                end - AUDIO_CACHE_START
            ) * 1000
        )

        segment = AUDIO_CACHE[
            local_start_ms:local_end_ms
        ]

        chunk_size = 500

        loudness_values = []

        for i in range(
            0,
            len(segment),
            chunk_size,
        ):

            chunk = segment[i:i + chunk_size]

            loudness_values.append(
                chunk.dBFS
            )

        if len(loudness_values) < 2:
            return 0

        burst_score = 0

        for i in range(
            1,
            len(loudness_values),
        ):

            diff = abs(
                loudness_values[i]
                - loudness_values[i - 1]
            )

            if diff > 8:

                burst_score += diff * 0.4

        return burst_score

    except:

        return 0
        
# ---------------- SILENCE SCORE ----------------
def calculate_silence_score(start, end):

    try:

        local_start_ms = int(
            (
                start - AUDIO_CACHE_START
            ) * 1000
        )

        local_end_ms = int(
            (
                end - AUDIO_CACHE_START
            ) * 1000
        )

        segment = AUDIO_CACHE[
            local_start_ms:local_end_ms
        ]

        chunk_size = 300

        silence_chunks = 0

        for i in range(
            0,
            len(segment),
            chunk_size,
        ):

            chunk = segment[i:i + chunk_size]

            if chunk.dBFS < -38:

                silence_chunks += 1

        return silence_chunks * 0.8

    except:

        return 0
        
# ---------------- AUTO REFRAME ----------------
def get_smart_crop_x(video_path, start_time, end_time):

    cap = cv2.VideoCapture(video_path)

    fps = cap.get(cv2.CAP_PROP_FPS)

    start_frame = int(start_time * fps)
    end_frame = int(end_time * fps)

    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)

    face_positions = []

    current_frame = start_frame

    frame_skip = 35

    while current_frame < end_frame:

        ret, frame = cap.read()

        if not ret:
            break

        if current_frame % frame_skip != 0:

            current_frame += 1
            continue

        h, w, _ = frame.shape

        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

        results = face_detector.process(rgb)

        if results.detections:

            biggest_area = 0
            best_x = w // 2

            for detection in results.detections:

                bbox = detection.location_data.relative_bounding_box

                bx = int(bbox.xmin * w)
                by = int(bbox.ymin * h)

                bw = int(bbox.width * w)
                bh = int(bbox.height * h)

                area = bw * bh

                if area > biggest_area:

                    biggest_area = area

                    best_x = bx + bw // 2

            face_positions.append(best_x)

        current_frame += 1

    cap.release()

    if len(face_positions) == 0:
        return None

    avg_x = int(sum(face_positions) / len(face_positions))

    return avg_x

# ---------------- DYNAMIC TRACKING ----------------
def get_dynamic_crop_positions(
    video_path,
    start_time,
    end_time,
):

    cap = cv2.VideoCapture(video_path)

    fps = cap.get(cv2.CAP_PROP_FPS)

    start_frame = int(start_time * fps)
    end_frame = int(end_time * fps)

    cap.set(
        cv2.CAP_PROP_POS_FRAMES,
        start_frame,
    )

    positions = []

    current_frame = start_frame

    frame_skip = 35

    last_x = None

    while current_frame < end_frame:

        ret, frame = cap.read()

        if not ret:
            break

        if current_frame % frame_skip != 0:

            current_frame += 1
            continue

        h, w, _ = frame.shape

        rgb = cv2.cvtColor(
            frame,
            cv2.COLOR_BGR2RGB,
        )

        results = face_detector.process(rgb)

        best_x = w // 2

        if results.detections:

            biggest_area = 0

            for detection in results.detections:

                bbox = detection.location_data.relative_bounding_box

                bx = int(bbox.xmin * w)
                bw = int(bbox.width * w)

                area = bw * bw

                if area > biggest_area:

                    biggest_area = area

                    best_x = bx + bw // 2

        # smoothing
        if last_x is not None:

            best_x = int(
                last_x * 0.7
                + best_x * 0.3
            )

        last_x = best_x

        positions.append(best_x)

        current_frame += 1

    cap.release()

    return positions
    

    
# ---------------- MAIN ----------------
def create_clips(start_limit=0, end_limit=None, max_clips=3):

    if INPUT_VIDEO is None:
        log("No video selected")
        return

    log("🚀 STARTING AI VIRAL CLIPPER (libx264 CPU mode)...\n")
    set_progress(0.05)

    full_video = VideoFileClip(INPUT_VIDEO)

    full_duration = full_video.duration

    if end_limit is None or end_limit > full_duration:
        end_limit = full_duration

    if start_limit < 0:
        start_limit = 0

    range_duration = end_limit - start_limit

    if range_duration < 30:
        log("Selected range too short")
        return

    transcribe_range(
        INPUT_VIDEO,
        start_limit,
        end_limit,
    )

    cache_range_audio(
        INPUT_VIDEO,
        start_limit,
        end_limit,
    )

    log("Generating candidates...")
    set_progress(0.15)

    # -----------------------------------
    # SMART CANDIDATE GENERATION
    # -----------------------------------

    candidates = find_smart_moments()

    # fallback if too few candidates
    if len(candidates) < 15:

        extra_needed = 20 - len(candidates)

        for _ in range(extra_needed):

            clip_length = random.randint(25, 40)

            max_start = range_duration - clip_length

            if max_start <= 0:
                continue

            local_start = random.uniform(0, max_start)

            local_end = local_start + clip_length

            real_start = start_limit + local_start
            real_end = start_limit + local_end

            candidates.append({
                "real_start": real_start,
                "real_end": real_end,
            })

    log(f"Generated {len(candidates)} smart candidates")

    # -----------------------------------
    # SCORING
    # -----------------------------------

    log("Scoring candidates...")
    set_progress(0.35)

    scored = []

    with ThreadPoolExecutor(
        max_workers=4
    ) as executor:

        results = executor.map(
            score_candidate,
            candidates,
        )

        for result in results:

            if result is not None:

                scored.append(result)

# -----------------------------------
# SELECT CLIPS
# -----------------------------------
    log("Selecting clips...")
    set_progress(0.70)

    # shuffle first to avoid same ordering
    random.shuffle(scored)

    # then sort
    scored.sort(key=lambda x: x["score"], reverse=True)

    # larger pool
    top_pool = scored[:30]

    # FULL RANDOM if only one clip requested
    if max_clips == 1:

        selected = [random.choice(top_pool)]

    else:

        selected = []

        MIN_DISTANCE = 18

        attempts = 0

        while len(selected) < max_clips and attempts < 200:

            attempts += 1

            candidate = random.choice(top_pool)

            too_close = False

            for existing in selected:

                distance = abs(candidate["real_start"] - existing["real_start"])

                if distance < MIN_DISTANCE:
                    too_close = True
                    break

            if not too_close:
                adjusted_start, adjusted_end = (
                    adjust_clip_boundaries(
                        candidate["real_start"],
                        candidate["real_end"],
                    )
                )

                candidate["real_start"] = adjusted_start

                candidate["real_end"] = adjusted_end

                selected.append(candidate)

    if len(selected) == 0:
        log("No clips selected")
        return
    set_progress(0.80)
    # -----------------------------------
    # RENDER CLIPS
    # -----------------------------------
    log("Rendering clips...")

    source_video = VideoFileClip(INPUT_VIDEO)

    for i, clip_data in enumerate(selected):

        log(f"Creating clip {i+1} of {len(selected)} | start: {clip_data['real_start']:.2f}s")

        rs = clip_data["real_start"]
        re = clip_data["real_end"]

        try:

            clip = source_video.subclip(rs, re)

        except:

            log("Retrying clip extraction...")

            temp_source = VideoFileClip(
                INPUT_VIDEO,
                audio=True,
            )

            clip = temp_source.subclip(rs, re)

        w, h = clip.size

        # -----------------------------------
        # FULL VERTICAL MODE
        # -----------------------------------

        if VIDEO_MODE == "Vertical":

            target_w = int(h * 9 / 16)

            positions = get_dynamic_crop_positions(
                INPUT_VIDEO,
                rs,
                re,
            )

            if len(positions) == 0:

                positions = [w // 2]

            avg_x = int(
                sum(positions) / len(positions)
            )

            avg_x = max(
                target_w // 2,
                min(
                    w - target_w // 2,
                    avg_x,
                )
            )

            clip = clip.crop(
                x_center=avg_x,
                width=target_w,
                height=h,
            ).resize((720, 1280))

            

        # -----------------------------------
        # SQUARE FOCUS MODE
        # -----------------------------------

        else:

            square_size = min(w, h)

            smart_x = get_smart_crop_x(
                INPUT_VIDEO,
                rs,
                re,
            )

            if smart_x is None:
                smart_x = w / 2

            smart_x = max(
                square_size // 2,
                min(w - square_size // 2, smart_x)
            )

            square_clip = clip.crop(
                x_center=smart_x,
                width=square_size,
                height=square_size,
            ).resize(width=720)

            from moviepy.editor import ColorClip

            bg = ColorClip(
                 size=(720, 1280),
                 color=(0, 0, 0),
            ).set_duration(clip.duration)

            square_clip = square_clip.set_position(
                ("center", 280)
            )

            clip = CompositeVideoClip(
                [
                    bg,
                    square_clip,
                ],
                size=(720, 1280),
            )
        # ---------------- VIRAL TITLE ----------------

        title_words_data = get_subtitles_from_cache(
            rs,
            min(rs + 12, re),
        )

        viral_title = ""

        if i < len(CUSTOM_TITLES):

            viral_title = CUSTOM_TITLES[i].strip()

        if viral_title == "":

            viral_title = ""

        title_clip = None
        if viral_title != "":
            title_img = Image.new(
                "RGBA",
                (720, 180),
                (0, 0, 0, 0),
            )

            draw = ImageDraw.Draw(title_img)

            try:

                title_font = ImageFont.truetype(
                    "assets/fonts/Montserrat-ExtraBold.ttf",
                    36,
                )

            except:

                title_font = ImageFont.load_default()

            bbox = draw.textbbox(
                (0, 0),
                viral_title,
                font=title_font,
            )

            text_width = bbox[2] - bbox[0]

            title_x = (720 - text_width) / 2

            # stroke
            padding_x = 30
            padding_y = 18

            box_x1 = title_x - padding_x
            box_y1 = 28

            box_x2 = (
                title_x
                + text_width
                + padding_x
            )

            box_y2 = 95

            draw.rounded_rectangle(
                (
                    box_x1,
                    box_y1,
                    box_x2,
                    box_y2,
                ),
                radius=22,
                fill=(255, 255, 255),
            )

            draw.text(
                (
                    title_x,
                    40,
                ),
                viral_title,
                font=title_font,
                fill=(0, 0, 0),
            )

            title_np = np.array(title_img)

            title_clip = (
                ImageClip(title_np)
                .set_start(0)
                .set_duration(3)
                .set_position(("center", 120))
            )
        # subtitles
        words_data = get_subtitles_from_cache(
            rs,
            re,
        )
       

        if len(words_data) == 0:

            words_data = [
                {
                    "word": "Amazing moment 🔥",
                    "start": 0,
                    "end": 2,
                }
            ]

        subtitle_clips = []

        if ENABLE_SUBTITLES:

            subtitle_clips = create_subtitle_clips(
                words_data
            )

        layers = [clip]
        if viral_title != "" and title_clip is not None:
            layers.append(title_clip)
        layers = layers + subtitle_clips

        # ---------------- LOGO ----------------

        if LOGO_PATH is not None and LOGO_PATH != "" and os.path.exists(LOGO_PATH):

            logo = (
                ImageClip(LOGO_PATH, transparent=True)
                .set_duration(clip.duration)
                .resize(width=int(LOGO_SIZE))
                .set_position((int(LOGO_X), int(LOGO_Y)))
            )
            

            layers.insert(1, logo)

        final = CompositeVideoClip(layers)


        full_text = " ".join(
            [w["word"] for w in words_data[:80]]
        ).strip()

        if full_text == "":
            full_text = "Amazing moment"

        title = generate_title(full_text)

        output_path = os.path.join(
            OUTPUT_DIR,
            f"{i + 1}.mp4",
        )

        # -----------------------------------
        # QUALITY MODES & ENCODER SETUP (Standard libx264 only)
        # -----------------------------------

        preset = "ultrafast"
        bitrate = "4M"

        ffmpeg_params = [
            "-loglevel",
            "quiet",
        ]

        if QUALITY_MODE == "Balanced":

            preset = "medium"
            bitrate = "6M"

        elif QUALITY_MODE == "High Quality":

            preset = "slow"
            bitrate = "10M"
            ffmpeg_params.extend(["-crf", "16"])

        # High Quality upscale params (applicable for any codec)
        if QUALITY_MODE == "High Quality":
            ffmpeg_params.extend([
                "-vf",
                "scale=1080:1920:flags=lanczos,unsharp=5:5:1.0",
            ])
        
        final.write_videofile(
            output_path,
            codec="libx264",
            preset=preset,
            bitrate=bitrate,
            threads=4,
            fps=24,
            audio_codec="aac",
            verbose=False,
            logger=silent_logger,
            ffmpeg_params=ffmpeg_params,
        )

        final.close()
        clip.close()
        try:
            clip.reader.close()
        except:
            pass

        try:
            if clip.audio:
                clip.audio.reader.close_proc()
        except:
            pass
    
        render_progress = (
            0.80
            + (
                (i + 1)
                / len(selected)
            ) * 0.18
        )

        set_progress(
            render_progress
        )
    source_video.close()

    full_video.close()

    set_progress(1.0)

    log("\n✨ AI VIRAL CLIPPER COMPLETED SUCCESSFULLY!")

# ---------------- RUN ----------------
def run_clipper(
    video_path,
    start_time,
    end_time,
    max_clips,
    subtitle_style="TikTok",
    subtitle_background=True,
    video_mode="Vertical",
    logo_path=None,
    logo_position="Top Right",
    logo_size=120,
    logo_x=570,
    logo_y=80,
    quality_mode="Fast",
    custom_titles=None,
    enable_subtitles=True,
    subtitle_font_size=58,
    log_callback=None,
    progress_callback=None,
):
    global LOG_CALLBACK
    global PROGRESS_CALLBACK
    global INPUT_VIDEO
    global SUBTITLE_STYLE
    global SUBTITLE_BACKGROUND
    global SUBTITLE_FONT_SIZE
    global VIDEO_MODE
    global LOGO_PATH
    global LOGO_POSITION
    global LOGO_SIZE
    global LOGO_X
    global LOGO_Y
    global QUALITY_MODE
    global CUSTOM_TITLES
    global ENABLE_SUBTITLES
   

    LOG_CALLBACK = log_callback
    PROGRESS_CALLBACK = progress_callback

    INPUT_VIDEO = video_path

    SUBTITLE_STYLE = subtitle_style
    SUBTITLE_BACKGROUND = subtitle_background
    SUBTITLE_FONT_SIZE = subtitle_font_size
    VIDEO_MODE = video_mode
    LOGO_PATH = logo_path
    LOGO_POSITION = logo_position

    LOGO_SIZE = logo_size
    LOGO_X = logo_x
    LOGO_Y = logo_y
    QUALITY_MODE = quality_mode
    ENABLE_SUBTITLES = enable_subtitles
    if custom_titles is None:

        CUSTOM_TITLES = []
        ENABLE_SUBTITLES = True

    else:

        CUSTOM_TITLES = custom_titles

    INPUT_VIDEO = video_path

    # reset output folder
    if os.path.exists(OUTPUT_DIR):
        shutil.rmtree(OUTPUT_DIR)

    os.makedirs(OUTPUT_DIR, exist_ok=True)

    create_clips(
        start_limit=start_time,
        end_limit=end_time,
        max_clips=max_clips,
    )
