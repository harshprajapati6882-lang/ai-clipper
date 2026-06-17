import customtkinter as ctk
from tkinter import filedialog
from PIL import Image, ImageTk, ImageDraw, ImageFont
import os
import time
import subprocess
import traceback
from clipper import run_clipper
import threading
import json
import psutil


selected_video = ""
selected_logo = ""
crop_position = 0.5
preview_logo_x = 160
preview_logo_y = 20

dragging_logo = False

PERFORMANCE_FILE = "performance_history.json"

def resize_logo(event):

    global logo_size_slider

    current = logo_size_slider.get()

    if event.delta > 0:

        current += 5

    else:

        current -= 5

    current = max(
        40,
        min(800, current)
    )

    logo_size_slider.set(current)

    
    
def add_log(message):
    # Safe thread UI update using app.after
    def update_ui():
        log_box.insert("end", f"{message}\n")
        log_box.see("end")
    app.after(0, update_ui)

def update_progress(value):
    # Safe thread UI update using app.after
    def update_ui():
        progress.set(value)
        percent = int(value * 100)
        progress_label.configure(
            text=f"{percent}%"
        )
    app.after(0, update_ui)

def load_performance_history():

    if not os.path.exists(PERFORMANCE_FILE):
        return []

    try:

        with open(
            PERFORMANCE_FILE,
            "r",
        ) as f:

            return json.load(f)

    except:
        return []


def save_performance_entry(entry):

    history = load_performance_history()

    history.insert(0, entry)

    history = history[:3]

    with open(
        PERFORMANCE_FILE,
        "w",
    ) as f:

        json.dump(history, f, indent=2)


def refresh_performance_box():

    performance_box.delete("1.0", "end")

    history = load_performance_history()

    if len(history) == 0:

        performance_box.insert(
            "end",
            "No performance data yet"
        )

        return

    for i, item in enumerate(history):

        performance_box.insert(
            "end",
            f"Run {i+1}\n"
        )

        performance_box.insert(
            "end",
            f"Render Time: {item['render_time']} sec\n"
        )

        performance_box.insert(
            "end",
            f"CPU Usage: {item['cpu']}%\n"
        )

        performance_box.insert(
            "end",
            f"Encoder: {item['encoder']}\n"
        )

        performance_box.insert(
            "end",
            "----------------------\n"
        )



def choose_video():
    global selected_video

    file_path = filedialog.askopenfilename(
        filetypes=[("Video Files", "*.mp4 *.mov *.mkv")]
    )

    if file_path:
        selected_video = file_path
        video_label.configure(text=os.path.basename(file_path))

def choose_logo():

    global selected_logo

    file_path = filedialog.askopenfilename(
        filetypes=[("Image Files", "*.png *.jpg *.jpeg")]
    )

    if file_path:

        selected_logo = file_path

        logo_label.configure(
            text=os.path.basename(file_path)
        )
        update_logo_preview()

def update_logo_preview(*args):

    preview = Image.new(
        "RGB",
        (220, 390),
        (0, 0, 0),
    )

    draw = ImageDraw.Draw(preview)

    # fake video area
    draw.rectangle(
        (
            0,
            90,
            220,
            310,
        ),
        fill=(40, 40, 40),
    )

    # logo preview
    if selected_logo != "" and os.path.exists(selected_logo):

        try:

            logo = Image.open(selected_logo).convert("RGBA")

            logo_size = int(
                logo_size_slider.get()
            )

            preview_scale = 220 / 720

            preview_logo_size = int(
                logo_size * preview_scale
            )

            logo = logo.resize(
                (
                    preview_logo_size,
                    preview_logo_size,
                )
            )

            global preview_logo_x
            global preview_logo_y

            x = int(preview_logo_x)
            y = int(preview_logo_y)

            preview.paste(
                logo,
                (x, y),
                logo,
            )

        except:
            pass

    # REAL STYLE-BASED SUBTITLE PREVIEW OVERLAY
    sub_text = "Amazing Moment 🔥"
    try:
        font_size = int(subtitle_font_size_slider.get() * (220 / 720))
    except:
        font_size = 18

    try:
        # Load Montserrat font, fallback to default
        preview_font = ImageFont.truetype(
            "assets/fonts/Montserrat-ExtraBold.ttf",
            font_size,
        )
    except:
        preview_font = ImageFont.load_default()

    # Calculate text bounds
    bbox = draw.textbbox((0, 0), sub_text, font=preview_font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    # Center horizontally and position near the bottom area (y = 330)
    sub_x = (220 - text_w) / 2
    sub_y = 330

    # Draw rounded background if enabled
    if subtitle_bg.get():
        pad_x = 10
        pad_y = 5
        draw.rounded_rectangle(
            (
                sub_x - pad_x,
                sub_y - pad_y,
                sub_x + text_w + pad_x,
                sub_y + text_h + pad_y + 4,
            ),
            radius=6,
            fill=(0, 0, 0, 180),
        )

    # Draw manual outline stroke (black background stroke) for legibility
    stroke_size = 1
    for dx in [-stroke_size, 0, stroke_size]:
        for dy in [-stroke_size, 0, stroke_size]:
            if dx != 0 or dy != 0:
                draw.text(
                    (sub_x + dx, sub_y + dy),
                    sub_text,
                    font=preview_font,
                    fill=(10, 10, 10),
                )

    # Determine colors based on active style
    text_color = (255, 255, 255)
    style = subtitle_style.get()
    if style == "MrBeast":
        text_color = (255, 255, 0)
    elif style == "TikTok":
        text_color = (0, 255, 180)
    elif style == "Podcast":
        text_color = (255, 220, 0)

    # Draw final primary subtitle text
    draw.text((sub_x, sub_y), sub_text, font=preview_font, fill=text_color)

    preview_tk = ImageTk.PhotoImage(preview)

    preview_label.configure(
        image=preview_tk,
        text="",
    )

    preview_label.image = preview_tk

def start_drag(event):

    global dragging_logo

    dragging_logo = True


def drag_logo(event):

    global preview_logo_x
    global preview_logo_y

    if not dragging_logo:
        return

    preview_logo_x = event.x
    preview_logo_y = event.y

    update_logo_preview()


def stop_drag(event):

    global dragging_logo

    dragging_logo = False
    
def open_clips_folder():
    folder = os.path.join(os.getcwd(), "clips")

    if os.path.exists(folder):
        try:
            if os.name == 'nt':
                os.startfile(folder)
            elif os.name == 'posix':
                import platform
                if platform.system() == 'Darwin':
                    subprocess.run(["open", folder])
                else:
                    subprocess.run(["xdg-open", folder])
        except Exception as e:
            add_log(f"Could not open clips folder: {e}")

def show_performance_popup():

    popup = ctk.CTkToplevel(app)
    popup.focus()

    popup.lift()

    popup.attributes(
        "-topmost",
        True,
    )

    popup.after(
        200,
        lambda: popup.attributes(
            "-topmost",
            False,
        )
    )

    popup.geometry("500x350")

    popup.title("Performance History")

    title = ctk.CTkLabel(
        popup,
        text="Performance History",
        font=("Arial", 24),
    )

    title.pack(pady=15)

    perf_box = ctk.CTkTextbox(
        popup,
        width=450,
        height=250,
    )

    perf_box.pack(
        padx=20,
        pady=10,
        fill="both",
        expand=False,
    )

    history = load_performance_history()

    if len(history) == 0:

        perf_box.insert(
            "end",
            "No performance data yet"
        )

        return

    for i, item in enumerate(history):

        perf_box.insert(
            "end",
            f"Run {i+1}\n"
        )

        perf_box.insert(
            "end",
            f"Render Time: {item['render_time']} sec\n"
        )

        perf_box.insert(
            "end",
            f"CPU Usage: {item['cpu']}%\n"
        )

        perf_box.insert(
            "end",
            f"Encoder: {item['encoder']}\n"
        )

        perf_box.insert(
            "end",
            "----------------------\n"
        )

def generate_clips():

    if selected_video == "":
        status_label.configure(text="Please select video")
        return

    try:
        start_time = start_entry.get()
        end_time = end_entry.get()
        clip_count = int(clips_entry.get())

        if start_time == "":
            start_time = 0
        else:
            start_time = float(start_time)

        if end_time == "":
            end_time = None
        else:
            end_time = float(end_time)

    except:
        status_label.configure(text="Invalid inputs")
        return

    progress.set(0.05)
    progress_label.configure(text="5%")

    status_label.configure(text="Processing video...")
    generate_btn.configure(state="disabled")

    def task():

        try:
            render_start = time.time()

            # Safe main-thread UI updates
            def set_status(text, val):
                status_label.configure(text=text)
                progress.set(val)
                progress_label.configure(text=f"{int(val*100)}%")

            app.after(0, lambda: set_status("Analyzing video...", 0.2))
            add_log("Analyzing video...")

            app.after(0, lambda: set_status("Finding viral moments...", 0.4))
            add_log("Finding viral moments...")

            preview_scale = 720 / 220

            custom_titles = titles_box.get("1.0", "end").splitlines()

            run_clipper(
                selected_video,
                start_time,
                end_time,
                clip_count,
                subtitle_style=subtitle_style.get(),
                subtitle_background=subtitle_bg.get(),
                video_mode=video_mode.get(),
                logo_path=selected_logo,

                logo_size=int(
                    logo_size_slider.get()
                ),

                logo_x=int(
                    preview_logo_x * preview_scale
                ),

                logo_y=int(
                    preview_logo_y * preview_scale
                ),
                quality_mode=quality_mode.get(),
                progress_callback=update_progress,
                log_callback=add_log,
                enable_subtitles=subtitle_enable_var.get(),
                subtitle_font_size=int(subtitle_font_size_slider.get()),
                custom_titles=custom_titles,
            )
            render_time = round(
                time.time() - render_start,
                2
            )

            cpu_usage = psutil.cpu_percent(interval=0.1)

            save_performance_entry(
                {
                    "render_time": render_time,
                    "cpu": cpu_usage,
                    "encoder": "libx264 (CPU)",
                }
            )

            add_log("Clips generated successfully")

            # Final updates on main thread
            app.after(0, lambda: progress.set(1.0))
            app.after(0, lambda: progress_label.configure(text="100%"))
            app.after(0, lambda: status_label.configure(text="DONE! Clips created successfully."))
            app.after(0, lambda: generate_btn.configure(state="normal"))
            app.after(0, open_clips_folder)

        except Exception as e:
            error_text = traceback.format_exc()
            add_log(error_text)
            print(error_text)
            
            app.after(0, lambda: generate_btn.configure(state="normal"))
            app.after(0, lambda: status_label.configure(text=f"Error: {str(e)}"))

    threading.Thread(target=task, daemon=True).start()


# ---------------- UI ----------------

ctk.set_appearance_mode("dark")

app = ctk.CTk()
app.geometry("980x620")
app.title("AI Viral Clipper")
app.resizable(True, True)

# ---------------- MAIN LAYOUT ----------------

main_frame = ctk.CTkFrame(app)

main_frame.pack(
    fill="both",
    expand=True,
    padx=20,
    pady=20,
)

# ---------------- LEFT PANEL ----------------

left_panel = ctk.CTkScrollableFrame(
    main_frame,
    width=360,
)

left_panel.pack(
    side="left",
    fill="y",
    padx=10,
    pady=10,
)

# ---------------- TITLE ----------------

title = ctk.CTkLabel(
    left_panel,
    text="AI Viral Clipper",
    font=("Arial", 24),
)

title.pack(pady=20)


# ---------------- INPUTS ----------------

select_btn = ctk.CTkButton(
    left_panel,
    text="Select Video",
    command=choose_video,
)

select_btn.pack(
    pady=10,
    padx=20,
    fill="x",
)

video_label = ctk.CTkLabel(
    left_panel,
    text="No video selected",
)

video_label.pack(pady=5)

# ---------------- COMPACT INPUT GRID ----------------

input_frame = ctk.CTkFrame(
    left_panel,
    fg_color="transparent",
)

input_frame.pack(
    fill="x",
    padx=15,
    pady=5,
)

# ---------------- ROW 1 ----------------

start_entry = ctk.CTkEntry(
    input_frame,
    placeholder_text="Start Time",
    width=160,
)

start_entry.grid(
    row=0,
    column=0,
    padx=5,
    pady=5,
)

end_entry = ctk.CTkEntry(
    input_frame,
    placeholder_text="End Time",
    width=160,
)

end_entry.grid(
    row=0,
    column=1,
    padx=5,
    pady=5,
)

# ---------------- ROW 2 ----------------

clips_entry = ctk.CTkEntry(
    input_frame,
    placeholder_text="Clip Count",
    width=160,
)

clips_entry.grid(
    row=1,
    column=0,
    padx=5,
    pady=5,
)

subtitle_style = ctk.CTkOptionMenu(
    input_frame,
    values=[
        "Classic",
        "TikTok",
        "MrBeast",
        "Podcast",
    ],
    width=160,
    command=update_logo_preview,  # Dynamic subtitle preview update!
)

subtitle_style.grid(
    row=1,
    column=1,
    padx=5,
    pady=5,
)

subtitle_style.set("TikTok")

# ---------------- ROW 3 ----------------

subtitle_bg = ctk.BooleanVar(
    value=True
)

subtitle_bg_checkbox = ctk.CTkCheckBox(
    input_frame,
    text="Subtitle BG",
    variable=subtitle_bg,
    command=update_logo_preview,  # Dynamic subtitle preview update!
)
subtitle_enable_var = ctk.BooleanVar(
    value=True
)

subtitle_enable_checkbox = ctk.CTkCheckBox(
    left_panel,
    text="Enable Subtitles",
    variable=subtitle_enable_var,
)

subtitle_enable_checkbox.pack(
    pady=5
)

subtitle_bg_checkbox.grid(
    row=2,
    column=0,
    padx=5,
    pady=5,
    sticky="w",
)

# ---------------- LOGO SLIDERS & BUTTONS ----------------

logo_btn = ctk.CTkButton(
    left_panel,
    text="Select Logo",
    command=choose_logo,
)

logo_btn.pack(
    pady=10,
    padx=20,
    fill="x",
)

logo_label = ctk.CTkLabel(
    left_panel,
    text="No logo selected",
)

logo_label.pack(pady=5)

logo_position = ctk.CTkOptionMenu(
    left_panel,
    values=[
        "Top Left",
        "Top Right",
        "Top Center",
        "Bottom Left",
        "Bottom Right",
        "Bottom Center",
        "Center",
    ],
    command=update_logo_preview,
)

logo_position.pack(
    pady=10,
    padx=20,
    fill="x",
)

logo_position.set("Top Right")
logo_size_slider = ctk.CTkSlider(
    left_panel,
    from_=10,
    to=800,
    command=update_logo_preview,
)

logo_size_slider.pack(
    pady=5,
    padx=20,
    fill="x",
)

logo_size_slider.set(120)

logo_y_slider = ctk.CTkSlider(
    left_panel,
    from_=0,
    to=1200,
    command=update_logo_preview,
)

logo_y_slider.pack(
    pady=5,
    padx=20,
    fill="x",
)

logo_y_slider.set(80)

logo_x_slider = ctk.CTkSlider(
    left_panel,
    from_=0,
    to=720,
    command=update_logo_preview,
)

logo_x_slider.pack(
    pady=5,
    padx=20,
    fill="x",
)

logo_x_slider.set(570)

# ---------------- SUBTITLE FONT SIZE SLIDER ----------------

subtitle_font_size_label = ctk.CTkLabel(
    left_panel,
    text="Subtitle Font Size: 58",
)
subtitle_font_size_label.pack(pady=(10, 0))

def on_font_size_change(*args):
    current_val = int(subtitle_font_size_slider.get())
    subtitle_font_size_label.configure(text=f"Subtitle Font Size: {current_val}")
    update_logo_preview()

subtitle_font_size_slider = ctk.CTkSlider(
    left_panel,
    from_=20,
    to=120,
    command=on_font_size_change,
)
subtitle_font_size_slider.pack(
    pady=5,
    padx=20,
    fill="x",
)
subtitle_font_size_slider.set(58)

# ---------------- QUALITY & VIDEO MODES ----------------

quality_mode = ctk.CTkOptionMenu(
    left_panel,
    values=[
        "Fast",
        "Balanced",
        "High Quality",
    ],
)

quality_mode.pack(
    pady=10,
    padx=20,
    fill="x",
)

quality_mode.set("Fast")
video_mode = ctk.CTkOptionMenu(
    left_panel,
    values=[
        "Vertical",
        "Square Focus",
    ],
)

video_mode.pack(
    pady=10,
    padx=20,
    fill="x",
)

video_mode.set("Vertical")

# ---------------- BUTTONS ----------------
titles_label = ctk.CTkLabel(
    left_panel,
    text="Custom Titles (one per line)",
)

titles_label.pack(
    pady=(10, 0)
)

titles_box = ctk.CTkTextbox(
    left_panel,
    height=100,
)

titles_box.pack(
    padx=20,
    pady=10,
    fill="x",
)

titles_box.insert(
    "1.0",
    "Nobody Saw This Coming\n"
    "This Changed Everything\n"
    "Big Mistake Everyone Makes"
)

generate_btn = ctk.CTkButton(
    left_panel,
    text="Generate Viral Clips",
    height=30,
    command=generate_clips,
    fg_color="black",
    hover_color="#222222",
)

generate_btn.pack(
    pady=12,
    padx=20,
    fill="x",
)

open_folder_btn = ctk.CTkButton(
    left_panel,
    text="Open Clips Folder",
    command=open_clips_folder,
)

open_folder_btn.pack(
    pady=10,
    padx=20,
    fill="x",
)
performance_btn = ctk.CTkButton(
    left_panel,
    text="Performance History",
    command=lambda: show_performance_popup(),
)

performance_btn.pack(
    pady=10,
    padx=20,
    fill="x",
)

# ---------------- PROGRESS ----------------

progress = ctk.CTkProgressBar(
    left_panel
)

progress.pack(
    pady=20,
    padx=20,
    fill="x",
)

progress.set(0)

status_label = ctk.CTkLabel(
    left_panel,
    text="",
    wraplength=250,
)

status_label.pack(pady=10)

progress_label = ctk.CTkLabel(
    left_panel,
    text="0%",
    font=("Arial", 16),
)

progress_label.pack(pady=5)

# ---------------- RIGHT PANEL ----------------

right_panel = ctk.CTkFrame(main_frame)

right_panel.pack(
    side="right",
    fill="both",
    expand=True,
    padx=10,
    pady=10,
)

preview_title = ctk.CTkLabel(
    right_panel,
    text="Reel Preview",
    font=("Arial", 20),
)

preview_title.pack(
    pady=(10, 5)
)

preview_label = ctk.CTkLabel(
    right_panel,
    text="",
)

preview_label.pack(
    pady=10
)

update_logo_preview()

preview_label.bind(
    "<Button-1>",
    start_drag
)
preview_label.bind(
    "<MouseWheel>",
    resize_logo
)

preview_label.bind(
    "<B1-Motion>",
    drag_logo
)

preview_label.bind(
    "<ButtonRelease-1>",
    stop_drag
)

# ---------------- LOGS ----------------

logs_title = ctk.CTkLabel(
    right_panel,
    text="Logs",
    font=("Arial", 22),
)

logs_title.pack(pady=10)

log_box = ctk.CTkTextbox(
    right_panel,
    height=500,
)

log_box.pack(
    padx=10,
    pady=10,
    fill="both",
    expand=False,
)

log_box.insert(
    "end",
    "Logs will appear here...\n"
)



app.mainloop()
