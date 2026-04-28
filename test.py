import httpx
import base64

response = httpx.post(
    "https://imagegen-genai.onrender.com/generate",
    json={"prompt": "a mountain lake at sunrise"},
    timeout=120.0
)

data = response.json()
print("Status     :", data["status"])
print("Prompt used:", data["prompt_used"])

# Save the image to a file so you can actually see it
if data["status"] == "success":
    img_bytes = base64.b64decode(data["image_base64"])
    with open("output.png", "wb") as f:
        f.write(img_bytes)
    print("Image saved to output.png ✓")