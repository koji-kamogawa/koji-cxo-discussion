import streamlit as st
import os
from openai import OpenAI
import time
import hmac

# ---------- 設定 ----------
API_KEY = os.environ.get("DEEPSEEK_API_KEY")
if not API_KEY:
    st.error("環境変数 DEEPSEEK_API_KEY が設定されていません")
    st.stop()

client = OpenAI(api_key=API_KEY, base_url="https://api.deepseek.com/v1")
MODEL = "deepseek-chat"  # deepseek-v4-flash 相当

ROLES = ["CEO", "CFO", "CTO", "COO", "CMO"]
NUM_TURNS = 10

# ---------- セッション初期化 ----------
if "started" not in st.session_state:
    st.session_state.started = False
    st.session_state.auto_play = False
    st.session_state.turn_count = 0
    st.session_state.history = []
    st.session_state.minutes = None
    st.session_state.topic = ""

# ---------------------------------------------------------
# パスワードの確認
# ---------------------------------------------------------
def check_password():
    PASSWD = os.environ.get('PASS_KEY')
    if not PASSWD:
        st.error("システムエラー: サーバー側にパスワードが設定されていません。")
        return False
        
    password = st.text_input("パスワードを入力してください", type="password")
    
    if not password:
        return False
        
    # タイミング攻撃を防ぐセキュアな比較
    if hmac.compare_digest(password, PASSWD):
        return True
    else:
        st.error("パスワードが間違っています。")
        return False

# ---------- ユーティリティ ----------
def call_llm(messages):
    response = client.chat.completions.create(
        model=MODEL,
        messages=messages,
        temperature=0.7,
        max_tokens=1024  # 500→1024に増加
    )
    return response.choices[0].message.content

def generate_turn():
    turn = st.session_state.turn_count
    role = ROLES[turn % len(ROLES)]
    topic = st.session_state.topic
    history = st.session_state.history

    if turn == 0:
        sys_prompt = "あなたはCxO会議の司会者です。以下のテーマについて会議を始めてください。最初の発言はCEOが行います。発言は必ず完結した文章で終えること。"
        user_prompt = f"テーマ: {topic}\n\n最初にCEOの発言を生成してください。"
    else:
        recent = "\n".join([f"{h['role']}: {h['content']}" for h in history[-3:]])
        sys_prompt = f"あなたはCxO会議の参加者です。役割: {role}。テーマ: {topic}。これまでの議論を踏まえて、{role}の視点から発言してください。他の役割の発言と矛盾しないように注意してください。発言は必ず完結した文章で終えること。"
        user_prompt = f"これまでの議論（直近）:\n{recent}\n\n次は{role}の発言です。"

    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt}
    ]

    content = call_llm(messages)
    st.session_state.history.append({"role": role, "content": content})
    st.session_state.turn_count += 1

def generate_minutes():
    full_history = "\n".join([f"{h['role']}: {h['content']}" for h in st.session_state.history])
    sys_prompt = "あなたは議事録作成者です。以下のCxO会議の議論を要約して、箇条書きの議事録を作成してください。テーマ、各役割の主な意見、合意点、今後のアクション項目を含めてください。"
    user_prompt = f"議論内容:\n{full_history}"
    messages = [
        {"role": "system", "content": sys_prompt},
        {"role": "user", "content": user_prompt}
    ]
    st.session_state.minutes = call_llm(messages)

# ---------- UI ----------
if check_password():
    
    st.title("🗣️ 擬似CxO会議アプリ")
    st.markdown("お題を入力して「会議を開始」を押すと、自動で10ターンの議論が始まります。")

    topic_input = st.text_area("お題（テーマ）", placeholder="例：新規事業の立ち上げについて", disabled=st.session_state.started)

    col1, col2 = st.columns([1, 5])
    with col1:
        if not st.session_state.started:
            if st.button("会議を開始", disabled=not topic_input):
                st.session_state.topic = topic_input
                st.session_state.started = True
                st.session_state.auto_play = True
                st.session_state.turn_count = 0
                st.session_state.history = []
                st.session_state.minutes = None
                st.rerun()
        else:
            st.write(f"ターン {st.session_state.turn_count}/{NUM_TURNS}")

    with col2:
        if st.session_state.started and st.session_state.turn_count < NUM_TURNS:
            if st.button("⏩ 次の発言へ"):
                generate_turn()
                st.rerun()
        elif st.session_state.turn_count >= NUM_TURNS and not st.session_state.minutes:
            with st.spinner("議事録を生成中..."):
                generate_minutes()
            st.rerun()

    # ---------- 会話表示 ----------
    if st.session_state.history:
        st.divider()
        st.subheader("議論の経過")
        for i, h in enumerate(st.session_state.history):
            with st.chat_message(name=h["role"].lower().replace(" ", "")):
                st.markdown(f"**{h['role']}** ({i+1}ターン目)")
                st.write(h["content"])

    # ---------- 議事録表示 ----------
    if st.session_state.minutes:
        st.divider()
        st.subheader("📝 議事録")
        st.markdown(st.session_state.minutes)
        if st.button("新しい会議を始める"):
            for key in ["started", "auto_play", "turn_count", "history", "minutes", "topic"]:
                if key == "minutes":
                    st.session_state[key] = None
                elif key in ["started", "auto_play"]:
                    st.session_state[key] = False
                elif key == "history":
                    st.session_state[key] = []
                else:
                    st.session_state[key] = 0
            st.rerun()