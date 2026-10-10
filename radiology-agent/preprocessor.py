import cv2

def preprocess_xray(image_path):
    # Load the image
    image = cv2.imread(image_path)

    # Convert to grayscale
    gray_image = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

    # Apply Gaussian blur
    blurred_image = cv2.GaussianBlur(gray_image, (5, 5), 0)

    # Perform edge detection using Canny
    edges = cv2.Canny(blurred_image, 100, 200)

    return edges

image_path = r"/mnt/c/Users/abdallah/AI-hospital-multi-agent-system/images.jfif"
edges = preprocess_xray(image_path)
cv2.imshow("Edges", edges)
cv2.waitKey(0)