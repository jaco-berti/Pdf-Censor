import json
import pytesseract
import cv2
import fitz
import os
import dearpygui.dearpygui as dpg
import threading
import time


def get_config_json():
    with open("config.json", "r") as file:
        return json.load(file)


EXPORT_DIR = "output"
IMPORT_DIR = "input"
TESSERACT_DIR = "C:\\Program Files\\Tesseract-OCR\\tesseract.exe"
VIEWPORT_WIDTH =  700
VIEWPORT_HEIGHT = 500
FIGMA_FONT_ZOOM = 4
BUTTONS_WIDTH = 125

pytesseract.pytesseract.tesseract_cmd = TESSERACT_DIR
is_dragging = False
last_mouse = (0,0)
dirname = ""


# threads
thread_censore = {"result": 1, "running": False} # 1: success, 0: error


if not os.path.exists(EXPORT_DIR):
    os.makedirs(EXPORT_DIR)


def censure_img_text(image_path, output_image_path):    
    img = cv2.imread(image_path)
    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)

    for i,text in enumerate(data["text"]):
        x = data["left"][i]
        y = data["top"][i]
        w = data["width"][i]
        h = data["height"][i]

        if text.strip() != "":
            for element in get_config_json()["blacklist"]:
                if element["included"] is True:
                    if element["text"].lower() in text.lower():
                        cv2.rectangle(img, (x,y), (x+w, y+h), (0,0,0), -1)
                elif element["text"].lower() == text.lower():
                        cv2.rectangle(img, (x,y), (x+w, y+h), (0,0,0), -1)

    cv2.imwrite(output_image_path, img, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        

def censure_docs_selected(import_dir):
    thread_censore["running"] = True
    export_to_pdf = get_config_json()["exportToPdf"] # se le immagini finali dovranno essere esportate in pdf o no
    export_format = get_config_json()["exportFormat"] # formato delle immagini esportate (se verranno trasformate in pdf sarà inutile)
    converted_dpi = get_config_json()["convertedDPI"] # dpi per la conversione da pdf a immagine (max: 360)

    if converted_dpi > 360:
        converted_dpi = 360

    import_files_names = os.listdir(import_dir)
    num_pages = 0
    output_images_paths = []
    to_censure_docs = []

    # debug print
    print(f'Censure docs function: [Selected Folder] {dirname}')

    for file in import_files_names:
        try:
            to_censure_docs.append(fitz.open(f'{import_dir}\\{file}'))
        except:
            thread_censore["result"] = 0
            thread_censore["running"] = False
            return 0

    for index_doc, doc in enumerate(to_censure_docs):
        for num_pages,page in enumerate(doc):
            png_image = page.get_pixmap(dpi=converted_dpi)
            png_image.save("page" + f'{num_pages}{export_format}')
        
        # save
        for j in range(num_pages + 1):
            image_path = f"{EXPORT_DIR}/output{j}{export_format}"
            censure_img_text("page" + f'{j}{export_format}', image_path)
            print(f"Censure docs function [Deleting censored page] page{j}{export_format}")
            os.remove(f'page{j}{export_format}')
            output_images_paths.append(image_path)

        #export if necessary
        if export_to_pdf:
            pdf = fitz.open()
            for image in output_images_paths:
                img_doc = fitz.open(image)
                rect = img_doc[0].rect
                pdf_page = pdf.new_page(width=rect.width, height=rect.height)
                pdf_page.insert_image(rect, filename=image)
                print(f"Censure docs function [Deleting output image] {image}")
                os.remove(image)
            pdf.save(f'{EXPORT_DIR}/{import_files_names[index_doc]}')

    print(f'Censure docs function [Success]')
    thread_censore["running"] = False


def get_center_width():
    return VIEWPORT_WIDTH / 2

def get_center_height():
    return VIEWPORT_HEIGHT / 2

def get_center_pos():
    return (get_center_width(), get_center_height())

def align_center(screen_x, screen_y, item):
    item_size = dpg.get_item_rect_size(item)
    center_pos = (screen_x, screen_y)
    print(item_size, center_pos)
    dpg.set_item_pos(item, ((center_pos[0] - item_size[0]) // 2, (center_pos[1] - item_size[1]) // 2))


def on_mouse_down():
    global is_dragging, last_mouse
    last_mouse = dpg.get_mouse_pos()
    is_dragging = True


def on_mouse_up():
    global is_dragging, last_mouse
    is_dragging = False


def on_mouse_move():
    global is_dragging
    global last_mouse
    
    if is_dragging:
        mx, my = dpg.get_mouse_pos()
        vx, vy = dpg.get_viewport_pos()

        dx = mx - last_mouse[0]
        dy = my - last_mouse[1]

        # sposta la finestra
        dpg.set_viewport_pos((vx + dx, vy + dy))
        last_mouse = mx, my
                

def on_dialog_open(sender, app_data):
    global dirname
    dirname = app_data["file_path_name"]

def on_censure():
    data = get_config_json()
    data["convertedDPI"] = dpg.get_value("input_dpi")
    with open("config.json", "w") as file:
        file.write(json.dumps(data, indent=4))

    if dirname == "":
        info_text = dpg.add_text("No folder selected", pos=(299, 468), parent="root", tag="info")
        dpg.bind_item_font(info_text, font_small_text)
        return

    try:
        dpg.delete_item("info")
    except Exception as e:
        print(e)

    thread_censore["result"] = 1
    threading.Thread(target=censure_docs_selected, args=(dirname,)).start()
    

def on_open_json():
    os.startfile("config.json")


def on_exportpdf_check(sender, app_data, user_data):
    data = get_config_json()
    with open("config.json", "w") as file:
        data["exportToPdf"] = app_data
        file.write(json.dumps(data, indent=4))


def on_open_output():
    os.startfile("output")


def check_threads():
    # thread censore
    if thread_censore["running"] and not dpg.does_item_exist("info_loading"):
        info = dpg.add_text(f"Loading", pos=(324, 468), parent="root", tag="info_loading")
        dpg.bind_item_font(info, font_small_text)
    elif not thread_censore["running"] and dpg.does_item_exist("info_loading"):
        dpg.delete_item("info_loading")
    
    if thread_censore["result"] == 0 and not dpg.does_item_exist("info_invalid_folder"):
        info = dpg.add_text("Invalid folder", pos=(303, 468), parent="root", tag="info_invalid_folder")
        dpg.bind_item_font(info, font_small_text)
    elif dpg.does_item_exist("info_loading"):
        dpg.delete_item("info_invalid_folder")


# open window
dpg.create_context()
dpg.create_viewport(title='Pdf censurer', width=VIEWPORT_WIDTH, height=VIEWPORT_HEIGHT, decorated=False)
dpg.set_viewport_pos((0, 0))


# handler
with dpg.handler_registry():
    dpg.add_mouse_move_handler(callback=on_mouse_move)
    dpg.add_mouse_down_handler(callback=on_mouse_down)
    dpg.add_mouse_release_handler(callback=on_mouse_up)


# create fonts
with dpg.font_registry() as global_fonts:
    font_title = dpg.add_font("Poppins-Regular.ttf", 14 + FIGMA_FONT_ZOOM)
    font_text = dpg.add_font("Poppins-Regular.ttf", 12 + FIGMA_FONT_ZOOM)
    font_small_text = dpg.add_font("Poppins-Regular.ttf", 11 + FIGMA_FONT_ZOOM)

dpg.bind_font(font_text)


# create textures
width, height, channels, data = dpg.load_image("pdf_censor.png")

with dpg.texture_registry():
    dpg.add_static_texture(width=width, height=height, default_value=data, tag="logo")


# create window
with dpg.window(
    tag="root",
    no_title_bar=True,
    no_resize=True,
    no_collapse=True,
    width=VIEWPORT_WIDTH,
    height=VIEWPORT_HEIGHT,
    pos=(0,0),
    no_background=True,
):
    dpg.add_file_dialog(directory_selector=True, show=False, callback=on_dialog_open, tag="1", width=400 ,height=300)
    title = dpg.add_text("Welcome to pdf censor", pos=(209, 64))
    dpg.add_text("Export to PDF", pos=(124, 200))
    exportpdf_checkbox = dpg.add_checkbox(pos=(296, 195), default_value=get_config_json()["exportToPdf"], callback=on_exportpdf_check)
    dpg.add_text("Converted DPI", pos=(124, 243))
    dpg.add_input_int(default_value=get_config_json()["convertedDPI"], width=50, pos=(296, 243), min_value=100, max_value=350, step=0, tag="input_dpi")
    dpg.add_button(label="Open blacklist json", width=BUTTONS_WIDTH, pos=(124, 286), callback=on_open_json)
    dpg.add_button(label="Select a folder", width=BUTTONS_WIDTH, pos=(453, 200), callback=lambda: dpg.show_item("1"))
    dpg.add_button(label="Censure documents", width=BUTTONS_WIDTH, pos=(453, 243), callback=on_censure)
    dpg.add_button(label="Open output folder", width=BUTTONS_WIDTH, pos=(453, 286), callback=on_open_output)


    # load textures
    dpg.add_image("logo", pos=(407,40), width=83, height=69)

    # load custom fonts
    dpg.bind_item_font(title, font_title)
    dpg.bind_item_font(exportpdf_checkbox, font_small_text)


    # load canvas
    with dpg.drawlist(parent="root", width=VIEWPORT_WIDTH-100, height=VIEWPORT_HEIGHT-100):
        dpg.draw_line((391, 41), (391, 100), color=(255, 255, 255, 255), thickness=1)


# themes
with dpg.theme(tag="dark_minimal") as global_theme:

    with dpg.theme_component(dpg.mvAll):

        dpg.add_theme_color(dpg.mvThemeCol_WindowBg, (20, 20, 20))

        dpg.add_theme_color(dpg.mvThemeCol_Text, (255, 255, 255))

        dpg.add_theme_style(dpg.mvStyleVar_FrameRounding, 4)
    
    with dpg.theme_component(dpg.mvButton):
        dpg.add_theme_color(dpg.mvThemeCol_Button, (230, 230, 230))
        dpg.add_theme_color(dpg.mvThemeCol_ButtonHovered, (255, 255, 255))
        dpg.add_theme_color(dpg.mvThemeCol_ButtonActive, (255, 255, 255))
        dpg.add_theme_color(dpg.mvThemeCol_Text, (0, 0, 0))

    with dpg.theme_component(dpg.mvInputInt):
        dpg.add_theme_color(dpg.mvThemeCol_FrameBg, (0, 0, 0, 0)) 
        dpg.add_theme_color(dpg.mvThemeCol_TextSelectedBg, (0, 0, 0, 200))


# show window
dpg.bind_theme(global_theme)
dpg.setup_dearpygui()
dpg.show_viewport()

# config
dpg.set_primary_window("root", True)

# main cicles
def check_threads_thread():
    if not dpg.is_dearpygui_running(): return
    check_threads()
    threading.Timer(0.1, check_threads_thread).start()
    
check_threads_thread()

while(dpg.is_dearpygui_running()):
    dpg.render_dearpygui_frame()   

# close cicle
dpg.destroy_context()


