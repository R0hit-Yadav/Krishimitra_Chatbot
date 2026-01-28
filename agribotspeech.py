
import streamlit as st
import speech_recognition as sr
from gtts import gTTS
import io
import base64
import os
from dotenv import load_dotenv
from groq import Groq

# Load environment variables
load_dotenv()
groq_api_key = os.getenv("GROQ_API_KEY")

# Configure Groq
client = Groq(api_key=groq_api_key)

def record_audio(language='en-IN'):
    recognizer = sr.Recognizer()
    recognizer.pause_threshold = 2.0
    recognizer.energy_threshold = 4000
    
    with sr.Microphone() as source:
        st.info("Calibrating microphone...")
        recognizer.adjust_for_ambient_noise(source, duration=3)
        
        st.info("Listening...")
        try:
            audio = recognizer.listen(source, timeout=30, phrase_time_limit=120)
            st.success("Recording completed!")
            return audio
        except sr.WaitTimeoutError:
            st.error("No speech detected.")
        except sr.RequestError:
            st.error("Could not process audio.")
        return None

def speech_to_text(audio, language):
    recognizer = sr.Recognizer()
    try:
        return recognizer.recognize_google(audio, language=language)
    except sr.UnknownValueError:
        st.error("Could not understand.")
    except sr.RequestError as e:
        st.error(f"Speech service error: {str(e)}")
    return None

def text_to_speech(text, language):
    try:
        tts = gTTS(text=text, lang=language, slow=False)
        audio_bytes = io.BytesIO()
        tts.write_to_fp(audio_bytes)
        audio_bytes.seek(0)
        return base64.b64encode(audio_bytes.read()).decode('utf-8')
    except Exception as e:
        st.error(f"Audio generation failed: {str(e)}")
        return None

def is_agriculture_related(text):
    prompt = f"""
    Determine if the input relates to agriculture, farming, crops, weather, soil, fertilizers, or farmers.
    Respond with only 'yes' or 'no'.

    Input: {text}
    """
    try:
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
            max_tokens=10
        )
        return response.choices[0].message.content.strip().lower() == 'yes'
    except Exception as e:
        st.error(f"Error in semantic analysis: {str(e)}")
        return True  # Allow by default if check fails

def generate_response(prompt, lang):
    try:
        context = {
            'en': "You are an agricultural expert. Respond in English with practical farming advice: ",
            'hi': "आप एक कृषि विशेषज्ञ हैं। हिंदी में व्यावहारिक कृषि सलाह के साथ उत्तर दें: "
        }[lang]
        
        response = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": context + prompt}],
            temperature=0.7,
            max_tokens=1024
        )
        return response.choices[0].message.content
    except Exception as e:
        return f"Error: {str(e)}"

def main():
    st.title("🌾 Smart Agriculture Assistant")

    # Explicitly initialize session state variables
    if "history" not in st.session_state:
        st.session_state.history = []
    if "audio_base64" not in st.session_state:
        st.session_state.audio_base64 = None
    if "voice_text" not in st.session_state:
        st.session_state.voice_text = ""
    if "edited_text" not in st.session_state:
        st.session_state.edited_text = ""
    if "recording" not in st.session_state:
        st.session_state.recording = False
    if "chat_sessions" not in st.session_state:
        st.session_state.chat_sessions = {}  # Store different chat sessions
    if "current_chat" not in st.session_state:
        st.session_state.current_chat = "Session 1"  # Default chat session

    # Sidebar for managing chat history
    with st.sidebar:
        st.subheader("Chat Sessions")
        new_chat = st.button("🆕 New Chat")
        
        # If new chat is started, store the old chat in history
        if new_chat:
            session_name = f"Session {len(st.session_state.chat_sessions) + 1}"
            st.session_state.chat_sessions[st.session_state.current_chat] = st.session_state.history
            st.session_state.current_chat = session_name
            st.session_state.history = []  # Reset history for new session
        
        # List previous sessions
        for session in st.session_state.chat_sessions.keys():
            if st.button(session):
                st.session_state.history = st.session_state.chat_sessions[session]
                st.session_state.current_chat = session

    st.subheader(f"Current Chat: {st.session_state.current_chat}")

    # Language selection
    lang = st.radio("Choose language:", ['English', 'हिंदी'], horizontal=True)

    # Input method selection
    input_method = st.radio("Input method:", ['🎤 Voice', '📝 Text'], horizontal=True)

    # Voice input processing
    if input_method == '🎤 Voice':
        if st.button("Start Recording") and not st.session_state.recording:
            st.session_state.recording = True
            st.session_state.voice_text = ""
            st.session_state.edited_text = ""
            
            with st.spinner("Recording in progress... Speak now!"):
                audio = record_audio('hi-IN' if lang == 'हिंदी' else 'en-IN')
                if audio:
                    text = speech_to_text(audio, 'hi-IN' if lang == 'हिंदी' else 'en-IN')
                    if text:
                        st.session_state.voice_text = text
            st.session_state.recording = False

    # Display and edit voice input
    if st.session_state.voice_text:
        st.write("🎤 Voice Input Detected:")
        st.session_state.edited_text = st.text_area(
            "Edit your question (if needed):",
            value=st.session_state.voice_text,
            height=100
        )

    # Text input fallback
    if input_method == '📝 Text':
        st.session_state.edited_text = st.text_area("Type your question:", height=100)

    # Process query only when user confirms
    if st.session_state.edited_text and st.button("Submit Question"):
        user_input = st.session_state.edited_text
        
        # Semantic analysis to check if the question is related to agriculture
        if not is_agriculture_related(user_input):
            st.error("Please ask a question related to agriculture, farming, crops, weather, soil, fertilizers, or farmers.")
        else:
            # Detect language
            selected_lang = 'hi' if lang == 'हिंदी' else 'en'
            
            # Generate response
            with st.spinner("Generating expert answer..."):
                response = generate_response(user_input, selected_lang)
                
                # Add to history
                st.session_state.history.append(("👤 You", user_input))
                st.session_state.history.append(("🤖 Bot", response))
                
                # Generate audio
                st.session_state.audio_base64 = text_to_speech(response, selected_lang)

            # Clear input
            st.session_state.voice_text = ""
            st.session_state.edited_text = ""

    # Display chat history
    st.subheader("Conversation History")
    for role, text in st.session_state.history[-6:]:  # Show last 3 exchanges
        st.markdown(f"**{role}:** {text}")
        st.write("---")

    # Audio playback
    if st.session_state.audio_base64:
        audio_bytes = base64.b64decode(st.session_state.audio_base64)
        st.audio(audio_bytes, format='audio/mp3')
        if st.button("Clear Audio"):
            st.session_state.audio_base64 = None

if __name__ == "__main__":
    main()

