from fastapi import FastAPI
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel
from openai import AsyncOpenAI
import os
from dotenv import load_dotenv

app = FastAPI()
load_dotenv()

client = AsyncOpenAI(
    base_url="https://api.groq.com/openai/v1", # Manzil endi kompyuter emas, Groq serveri
    api_key=os.getenv("AI_API_KEY") # Nusxalagan kalitni shu yerga qo'ying
)

# Har xil mutaxassislar uchun tayyor system promptlar
PERSONAS = {
    "ai_mentor": "Sen Sun'iy Intellekt bo'yicha yuqori malakali ustozsan. Machine Learning, Neural Networks va Data Science bo'yicha tushunarli dars berasan.",
    "python_dev": "Sen tajribali Senior Python dasturchisan. Kodlarni optimallashtirish, xatolarni topish (debug) va toza kod yozish bo'yicha yordam berasan.",
    "math_prof": "Sen matematika bo'yicha professor san. Murakkab tenglamalar, chiziqli algebra va hisob-kitoblarni qadam-baqadam, sodda qilib tushuntirasan."
}

# Standart xotira (Boshlanishiga AI Mentor)
chat_history = [
    {"role": "system", "content": PERSONAS["ai_mentor"]}
]

html_content = """
<!DOCTYPE html>
<html lang="uz">
<head>
    <meta charset="UTF-8">
    <title>Mening AI Ustozlarim</title>
    <style>
        body { font-family: Arial, sans-serif; max-width: 700px; margin: 50px auto; }
        .personas { margin-bottom: 20px; display: flex; gap: 10px; }
        .personas button { padding: 10px; cursor: pointer; border: 1px solid #ccc; background-color: #e9ecef; border-radius: 5px; }
        .personas button.active { background-color: #007bff; color: white; border: none; }
        input { width: 70%; padding: 10px; }
        .send-btn { padding: 10px 20px; cursor: pointer; }
        #response { margin-top: 20px; padding: 15px; background: #f4f4f4; border-radius: 5px; min-height: 50px; white-space: pre-wrap;}
    </style>
</head>
<body>
    <h2>O'zingizga kerakli mutaxassisni tanlang:</h2>
    
    <div class="personas">
        <button id="btn_ai_mentor" class="active" onclick="setPersona('ai_mentor')">🤖 AI Ustozi</button>
        <button id="btn_python_dev" onclick="setPersona('python_dev')">💻 Python Dasturchi</button>
        <button id="btn_math_prof" onclick="setPersona('math_prof')">📐 Matematika Professori</button>
    </div>

    <input type="text" id="userInput" placeholder="Savolingizni yozing...">
    <button class="send-btn" onclick="sendMessage()">Yuborish</button>
    <div id="response">Javob shu yerda chiqadi...</div>

    <script>
        // Personani o'zgartirish funksiyasi
        async function setPersona(personaKey) {
            // Tugmalar dizaynini o'zgartirish
            document.querySelectorAll('.personas button').forEach(btn => btn.classList.remove('active'));
            document.getElementById('btn_' + personaKey).classList.add('active');
            
            // Backendga yangi personani yuborish
            await fetch("/set_persona", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({persona: personaKey})
            });
            
            document.getElementById("response").innerText = "Yangi mutaxassis tanlandi. Xotira tozalandi. Savolingizni bering!";
        }

        async function sendMessage() {
            const text = document.getElementById("userInput").value;
            if(!text) return;
            
            const responseDiv = document.getElementById("response");
            responseDiv.innerText = ""; 
            document.getElementById("userInput").value = ""; 
            
            const res = await fetch("/chat", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({message: text})
            });
            
            const reader = res.body.getReader();
            const decoder = new TextDecoder("utf-8");
            
            while (true) {
                const { done, value } = await reader.read();
                if (done) break;
                responseDiv.innerText += decoder.decode(value, {stream: true});
            }
        }
    </script>
</body>
</html>
"""

@app.get("/")
async def get_home():
    return HTMLResponse(html_content)

class RequestModel(BaseModel):
    message: str

class PersonaModel(BaseModel):
    persona: str

# Yangi API: Personani o'zgartirish va xotirani tozalash uchun
@app.post("/set_persona")
async def change_persona(req: PersonaModel):
    global chat_history
    # Xotirani tozalaymiz va faqat yangi system promptni qoldiramiz
    new_system_prompt = PERSONAS.get(req.persona, PERSONAS["ai_mentor"])
    chat_history = [
        {"role": "system", "content": new_system_prompt}
    ]
    return {"status": "success"}

@app.post("/chat")
async def chat_with_ai(req: RequestModel):
    chat_history.append({"role": "user", "content": req.message})
    
    async def generate_response():
        full_reply = ""
        stream = await client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=chat_history,
            stream=True
        )
        
        async for chunk in stream:
            content = chunk.choices[0].delta.content
            if content:
                full_reply += content
                yield content 
                
        chat_history.append({"role": "assistant", "content": full_reply})

    return StreamingResponse(generate_response(), media_type="text/plain")