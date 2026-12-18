import sounddevice as sd
import numpy as np

print("Default devices:", sd.default.device)
print("Speak normally for 5 seconds...")
audio = sd.rec(
    int(5 * 16000),
    samplerate=16000,
    channels=1,
    dtype="float32"
)
sd.wait()

audio = audio[:, 0]
rms = float(np.sqrt(np.mean(audio ** 2)))
peak = float(np.max(np.abs(audio)))

print(f"RMS audio level: {rms:.6f}")
print(f"Peak audio level: {peak:.6f}")

if peak < 0.001:
    print("RESULT: Almost no audio detected. Check microphone/device permissions.")
elif rms < 0.0045:
    print("RESULT: Audio is quiet; Aven's current speech threshold may be too high.")
else:
    print("RESULT: Audio level looks measurable. Check VAD and transcription next.")
