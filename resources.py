import pygame
import os
from settings import PATHS


def scale_contain(image, max_width, max_height, smooth=None):
    """保持原始宽高比, 将图片完整缩放到 max_width x max_height 盒子内。"""
    if image is None:
        return None
    max_width = max(1, int(max_width))
    max_height = max(1, int(max_height))
    width, height = image.get_size()
    if width <= 0 or height <= 0:
        return image
    factor = min(max_width / width, max_height / height)
    new_w = max(1, int(round(width * factor)))
    new_h = max(1, int(round(height * factor)))
    if (new_w, new_h) == (width, height):
        return image
    if smooth is None:
        # 大幅缩小使用平滑缩放, 像素风小图/放大使用最近邻以保持锐利
        smooth = max(width, height) > 2 * max(max_width, max_height)
    if smooth and hasattr(pygame.transform, 'smoothscale'):
        return pygame.transform.smoothscale(image, (new_w, new_h))
    return pygame.transform.scale(image, (new_w, new_h))


class ResourceManager:
    def __init__(self):
        self.images = {}
        self.player_frames = {}
        self.enemy_frames = {}
        self.item_frames = {}
        self.current_frame = {}
        self.animation_timer = {}
        self.animation_speed = 0.15
        
    def load_player_spritesheet(self, cols=4, rows=4, frame_width=80, frame_height=80):
        player_path = os.path.join(PATHS['CHARACTERS'], 'player.png')
        if os.path.exists(player_path):
            try:
                sheet = pygame.image.load(player_path).convert_alpha()
                sheet_width, sheet_height = sheet.get_size()
                
                print(f"图片尺寸: {sheet_width}x{sheet_height}")
                
                if self.smart_split_player_image(frame_width, frame_height):
                    return True
                
                actual_frame_width = sheet_width // cols
                actual_frame_height = sheet_height // rows
                
                if actual_frame_width >= 10 and actual_frame_height >= 10:
                    self.player_frames = []
                    for row in range(rows):
                        for col in range(cols):
                            x = col * actual_frame_width
                            y = row * actual_frame_height
                            frame = sheet.subsurface(pygame.Rect(x, y, actual_frame_width, actual_frame_height))
                            frame = pygame.transform.scale(frame, (frame_width, frame_height))
                            self.player_frames.append(frame)
                    
                    if self.player_frames:
                        self.images['player'] = self.player_frames[0]
                        print(f"网格分割成功: {len(self.player_frames)} 帧")
                    return True
                
                self.player_frames = [pygame.transform.scale(sheet, (frame_width, frame_height))]
                self.images['player'] = self.player_frames[0]
                print("使用整张图片")
                return True
                
            except Exception as e:
                print(f"加载玩家精灵图失败: {e}")
                return False
        return False
    
    def smart_split_player_image(self, target_width=80, target_height=80):
        player_path = os.path.join(PATHS['CHARACTERS'], 'player.png')
        if not os.path.exists(player_path):
            return False
        
        try:
            sheet = pygame.image.load(player_path).convert_alpha()
            width, height = sheet.get_size()
            pixels = pygame.surfarray.array_alpha(sheet)
            
            contours = self.find_contours(pixels)
            
            if not contours:
                print("未检测到任何元素，使用整张图片")
                self.player_frames = [pygame.transform.scale(sheet, (target_width, target_height))]
                self.images['player'] = self.player_frames[0]
                return True
            
            self.player_frames = []
            for i, contour in enumerate(contours):
                min_x, min_y, max_x, max_y = contour
                frame_width = max_x - min_x
                frame_height = max_y - min_y
                
                if frame_width < 10 or frame_height < 10:
                    continue
                
                max_x = min(max_x, width)
                max_y = min(max_y, height)
                frame_width = max_x - min_x
                frame_height = max_y - min_y
                
                if frame_width < 10 or frame_height < 10:
                    continue
                
                try:
                    rect = pygame.Rect(min_x, min_y, frame_width, frame_height)
                    frame = sheet.subsurface(rect)
                    frame = pygame.transform.scale(frame, (target_width, target_height))
                    self.player_frames.append(frame)
                except Exception:
                    continue
            
            if self.player_frames:
                self.images['player'] = self.player_frames[0]
                print(f"智能分割成功: {len(self.player_frames)} 个元素")
            else:
                self.player_frames = [pygame.transform.scale(sheet, (target_width, target_height))]
                self.images['player'] = self.player_frames[0]
                print("智能分割失败，使用整张图片")
            
            return True
        except Exception as e:
            print(f"智能分割失败: {e}")
            return False
    
    def find_contours(self, alpha_array):
        height, width = alpha_array.shape
        visited = [[False for _ in range(width)] for _ in range(height)]
        contours = []
        
        for y in range(height):
            for x in range(width):
                if alpha_array[y][x] > 10 and not visited[y][x]:
                    contour = self.flood_fill(alpha_array, x, y, visited)
                    contours.append(contour)
        
        contours.sort(key=lambda c: (c[1], c[0]))
        return contours
    
    def flood_fill(self, alpha_array, start_x, start_y, visited):
        height, width = alpha_array.shape
        stack = [(start_x, start_y)]
        min_x, min_y = start_x, start_y
        max_x, max_y = start_x, start_y
        
        while stack:
            x, y = stack.pop()
            
            if x < 0 or x >= width or y < 0 or y >= height:
                continue
            if visited[y][x]:
                continue
            if alpha_array[y][x] <= 10:
                continue
            
            visited[y][x] = True
            min_x = min(min_x, x)
            min_y = min(min_y, y)
            max_x = max(max_x, x)
            max_y = max(max_y, y)
            
            stack.append((x + 1, y))
            stack.append((x - 1, y))
            stack.append((x, y + 1))
            stack.append((x, y - 1))
        
        return (min_x, min_y, min(max_x + 1, width), min(max_y + 1, height))
    
    def load_class_image(self, char_class, frame_width=256, frame_height=256):
        class_image_map = {
            'warrior': '111_card_1.png',
            'mage': '198_card_1.png',
            'archer': '076_card_1.png',
            'priest': '106_card_1.png',
            'necromancer': '105_card_1.png',
            'assassin': '090_card_1.png',
        }
        class_filename = class_image_map.get(char_class, f'{char_class}.png')
        search_paths = [
            os.path.join(PATHS['CHARACTERS'], class_filename),
            os.path.join(PATHS['CHARACTERS'], 'frames', class_filename),
            os.path.join(PATHS['CHARACTERS'], char_class, class_filename),
            os.path.join(PATHS['CHARACTERS'], 'player', class_filename),
        ]
        
        for class_image_path in search_paths:
            if os.path.exists(class_image_path):
                try:
                    image = pygame.image.load(class_image_path).convert_alpha()
                    image = scale_contain(image, frame_width, frame_height, smooth=True)
                    self.player_frames[char_class] = [image]
                    self.current_frame[char_class] = 0
                    self.animation_timer[char_class] = 0
                    print(f"成功加载职业图片: {char_class} ({class_image_path})")
                    return True
                except Exception as e:
                    print(f"加载职业图片失败: {e}")
                    continue
        
        frames_dirs = [
            os.path.join(PATHS['CHARACTERS'], 'frames', char_class),
            os.path.join(PATHS['CHARACTERS'], char_class),
        ]
        
        for frames_dir in frames_dirs:
            if os.path.isdir(frames_dir):
                try:
                    frame_files = sorted([f for f in os.listdir(frames_dir) if f.endswith('.png')])
                    if not frame_files:
                        continue
                    self.player_frames[char_class] = []
                    for frame_file in frame_files:
                        frame_path = os.path.join(frames_dir, frame_file)
                        frame = pygame.image.load(frame_path).convert_alpha()
                        frame = scale_contain(frame, frame_width, frame_height, smooth=True)
                        self.player_frames[char_class].append(frame)
                    self.current_frame[char_class] = 0
                    self.animation_timer[char_class] = 0
                    print(f"成功加载职业动画: {char_class} ({len(frame_files)}帧)")
                    return True
                except Exception as e:
                    print(f"加载职业动画失败: {e}")
                    continue
        
        return False
    
    def get_player_frame(self, delta_time=0, char_class='warrior'):
        if char_class not in self.player_frames:
            if not self.load_class_image(char_class):
                self.load_player_spritesheet()
                if self.player_frames:
                    default_key = list(self.player_frames.keys())[0] if isinstance(self.player_frames, dict) else None
                    if default_key:
                        return self.player_frames[default_key][0]
                    return None
        
        frames = self.player_frames.get(char_class, [])
        if frames:
            timer = self.animation_timer.get(char_class, 0)
            timer += delta_time
            if timer >= self.animation_speed:
                current = self.current_frame.get(char_class, 0)
                current = (current + 1) % len(frames)
                self.current_frame[char_class] = current
                timer = 0
            self.animation_timer[char_class] = timer
            return frames[self.current_frame.get(char_class, 0)]
        
        if 'player' in self.images:
            return self.images['player']
        
        return None
    
    def load_enemy_image(self, image_name, frame_width=80, frame_height=80):
        """加载敌人图片"""
        if not hasattr(self, 'enemy_frames'):
            self.enemy_frames = {}
        
        if image_name in self.enemy_frames:
            return True
        
        enemy_path = os.path.join(PATHS['ENEMIES'], image_name)
        boss_path = os.path.join(PATHS['ENEMIES'], 'BOSS', image_name)

        extensions = ['', '.bmp', '.png', '.jpg', '.jpeg']
        found_path = None
        for base_path in (enemy_path, boss_path):
            for ext in extensions:
                test_path = base_path + ext
                if os.path.exists(test_path):
                    found_path = test_path
                    break
            if found_path:
                break
        
        if found_path:
            try:
                image = pygame.image.load(found_path)
                image = scale_contain(image, frame_width, frame_height)
                self.enemy_frames[image_name] = [image]
                print(f"成功加载敌人图片: {image_name}")
                return True
            except Exception as e:
                print(f"加载敌人图片失败: {e}")
                return False
        
        return False
    
    def get_enemy_frame(self, image_name):
        """获取敌人图片"""
        if image_name not in self.enemy_frames:
            self.load_enemy_image(image_name)
        
        frames = self.enemy_frames.get(image_name, [])
        if frames:
            return frames[0]
        
        return None
    
    def load_item_image(self, image_name, frame_width=40, frame_height=40):
        """加载物品图片"""
        if image_name in self.item_frames:
            return True
        
        item_path = os.path.join(PATHS['ITEMS'], image_name)
        
        extensions = ['', '.bmp', '.png', '.jpg', '.jpeg']
        found_path = None
        for ext in extensions:
            test_path = item_path + ext
            if os.path.exists(test_path):
                found_path = test_path
                break
        
        if found_path:
            try:
                image = pygame.image.load(found_path)
                image = scale_contain(image, frame_width, frame_height)
                self.item_frames[image_name] = image
                return True
            except Exception as e:
                print(f"加载物品图片失败: {e}")
                return False
        
        return False
    
    def get_item_image(self, image_name, frame_width=40, frame_height=40):
        """获取物品图片"""
        cache_key = f"{image_name}_{frame_width}_{frame_height}"
        
        if cache_key not in self.item_frames:
            item_path = os.path.join(PATHS['ITEMS'], image_name)
            
            extensions = ['', '.bmp', '.png', '.jpg', '.jpeg']
            found_path = None
            for ext in extensions:
                test_path = item_path + ext
                if os.path.exists(test_path):
                    found_path = test_path
                    break
            
            if found_path:
                try:
                    image = pygame.image.load(found_path)
                    image = scale_contain(image, frame_width, frame_height)
                    self.item_frames[cache_key] = image
                except Exception as e:
                    print(f"加载物品图片失败: {e}")
        
        return self.item_frames.get(cache_key)

resource_manager = ResourceManager()
