"""

通过标签信息以及图片查找对应的类别图片位置信息

"""

import cv2



# img_path = "./YOLO_FIRE_SMOKE/images/test/bothFireAndSmoke_CV000000.jpg"
# label_path = "./YOLO_FIRE_SMOKE/labels/test/bothFireAndSmoke_CV000000.txt"

# img_path = "./Hardhat_Vest_Dataset_PPE_raw/images/train/000003.jpg"
# label_path = "./Hardhat_Vest_Dataset_PPE_raw/labels/train/000003.txt"


# img_path = "./vest_v1i_yolov11/train/images/00380_jpg.rf.309a56777c5645886b201ab693368172.jpg"
# label_path = "./vest_v1i_yolov11/train/labels/00380_jpg.rf.309a56777c5645886b201ab693368172.txt"
img_path = "/Users/frontis/Desktop/SH/data_pool_system/datasets/Smoke-Fire-Detection-YOLO/Smoke-Fire-Detection-YOLO/data/train/images/WEB07060.jpg"
label_path = "/Users/frontis/Desktop/SH/data_pool_system/datasets/Smoke-Fire-Detection-YOLO/Smoke-Fire-Detection-YOLO/data/train/labels/WEB07060.txt"

img = cv2.imread(img_path)
h, w, _ = img.shape

with open(label_path) as f:
    for line in f:
        cls, xc, yc, bw, bh = map(float, line.split())
        xc, yc, bw, bh = xc*w, yc*h, bw*w, bh*h
        x1 = int(xc - bw/2)
        y1 = int(yc - bh/2)
        x2 = int(xc + bw/2)
        y2 = int(yc + bh/2)

        color = (0, 255, 0) if int(cls) == 0 else (0, 0, 255)
        cv2.rectangle(img, (x1,y1), (x2,y2), color, 2)
        cv2.putText(img, f"class {int(cls)}", (x1, y1-5),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2)

cv2.imshow("vis", img)
cv2.waitKey(0)
