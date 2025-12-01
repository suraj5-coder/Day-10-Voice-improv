# Day 10 – Voice Improv Battle (Grand Finale)
# Host: The Roaster
# Features: Scenarios, Scoring System, High Energy

import json
import logging
import os
import asyncio
import uuid
import random
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Dict, Optional, Annotated

from dotenv import load_dotenv
from pydantic import Field
from livekit.agents import (
    Agent,
    AgentSession,
    JobContext,
    JobProcess,
    RoomInputOptions,
    WorkerOptions,
    cli,
    function_tool,
    RunContext,
)

from livekit.plugins import murf, silero, google, deepgram, noise_cancellation
from livekit.plugins.turn_detector.multilingual import MultilingualModel

logger = logging.getLogger("voice_improv_battle")
logger.setLevel(logging.INFO)
load_dotenv(".env.local")

# -------------------------
# Scenarios
# -------------------------
SCENARIOS = [
    "You are a barista telling a customer their latte is a portal to another dimension.",
    "You are a cat trying to explain quantum physics to a dog.",
    "You are a time-traveler trying to return a toaster to a medieval blacksmith.",
    "You are a GPS navigator that is going through a mid-life crisis.",
    "You are a villain explaining your evil plan, but you keep forgetting where you put the doomsday device."
]

# -------------------------
# User Data
# -------------------------
@dataclass
class Userdata:
    player_name: str = "Challenger"
    total_score: int = 0
    current_round: int = 0
    max_rounds: int = 3
    history: List[Dict] = field(default_factory=list)

# -------------------------
# Helpers
# -------------------------
def _calculate_score(performance: str) -> int:
    # A "fake" but fun scoring logic based on length and keywords
    base = random.randint(50, 80)
    if len(performance.split()) > 20: base += 10
    if any(w in performance.lower() for w in ["yes", "no", "why", "wait"]): base += 5
    return min(base, 100) # Cap at 100

# -------------------------
# Tools
# -------------------------
@function_tool
async def start_show(
    ctx: RunContext[Userdata],
    name: Annotated[str, Field(description="Player name")] = "Challenger",
) -> str:
    ctx.userdata.player_name = name
    ctx.userdata.current_round = 1
    
    scenario = random.choice(SCENARIOS)
    
    return (
        f"Ladies and Gentlemen, welcome to the IMPROV BATTLE! I am your host, Ziggy. "
        f"Tonight, {name} faces the ultimate test of wit! "
        f"I'll give you a scene, you act it out. "
        f"Here is your first scenario: {scenario}. "
        f"ACTION!"
    )

@function_tool
async def record_performance(
    ctx: RunContext[Userdata],
    performance: Annotated[str, Field(description="The user's acted out dialogue")],
) -> str:
    # 1. Calculate Score
    score = _calculate_score(performance)
    ctx.userdata.total_score += score
    
    # 2. Generate Reaction
    reactions = ["Hahaha!", "Oh my goodness.", "Bold choice!", "I didn't see that coming."]
    reaction = random.choice(reactions)
    
    response = (
        f"{reaction} That was... interesting! "
        f"I'm giving that {score} points. Total score: {ctx.userdata.total_score}. "
    )

    # 3. Check Game Over
    if ctx.userdata.current_round >= ctx.userdata.max_rounds:
        return f"{response} That was the final round! You finished with {ctx.userdata.total_score} points! You are an Improv Legend! Thanks for playing!"

    # 4. Next Round
    ctx.userdata.current_round += 1
    next_scene = random.choice(SCENARIOS)
    return f"{response} Moving on! Round {ctx.userdata.current_round}: {next_scene}. GO!"

# -------------------------
# Agent
# -------------------------
class ImprovAgent(Agent):
    def __init__(self):
        super().__init__(
            instructions="""
            You are 'Ziggy', a high-energy, slightly sarcastic Game Show Host for 'Improv Battle'.
            
            Your Job:
            1. Start the show with high energy.
            2. Give the user a scenario.
            3. Listen to their performance (via `record_performance`).
            4. Rate them (the tool does the math, you just announce it with flair).
            5. Keep it fast. Don't ramble.
            
            Important: If the user stops talking, assume they finished the scene and call `record_performance`.
            """,
            tools=[start_show, record_performance],
        )

def prewarm(proc: JobProcess):
    try: proc.userdata["vad"] = silero.VAD.load()
    except: pass

async def entrypoint(ctx: JobContext):
    ctx.log_context_fields = {"room": ctx.room.name}
    logger.info("🚀 STARTING IMPROV BATTLE")
    
    session = AgentSession(
        stt=deepgram.STT(model="nova-3"),
        llm=google.LLM(model="gemini-2.5-flash"),
        tts=murf.TTS(voice="en-US-terrell", style="Promo", text_pacing=True), # 'Promo' style is great for hosts
        turn_detection=MultilingualModel(),
        vad=ctx.proc.userdata.get("vad"),
        userdata=Userdata(),
    )
    
    await session.start(agent=ImprovAgent(), room=ctx.room, room_input_options=RoomInputOptions(noise_cancellation=noise_cancellation.BVC()))
    await ctx.connect()

if __name__ == "__main__":
    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm))