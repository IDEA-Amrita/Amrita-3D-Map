import { createMapTools, type MapToolArgs, type WalkOption } from "./voice";
import type { FilterCategory } from "@/types/campus";

type Conversation = {
  code: string;
  origin: string;
  lookup: (query: string) => WalkOption[];
  navigate: (id: string) => void;
  getDetails?: (id: string) => Record<string, unknown> | null;
  focusPlace?: (id: string) => void;
  filterCategory?: (category: FilterCategory) => void;
  startTour?: (tourId: string) => void;
  status: (text: string) => void;
  ready: () => void;
  ended: (reason: string) => void;
};

type LiveEvent = {
  setupComplete?: object;
  serverContent?: {
    interrupted?: boolean;
    turnComplete?: boolean;
    outputTranscription?: { text?: string };
    modelTurn?: { parts: { inlineData?: { mimeType: string; data: string } }[] };
  };
  toolCall?: {
    functionCalls: { id?: string; name: string; args?: MapToolArgs }[];
  };
  error?: object;
};

const endpoint = "wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContentConstrained";

export function startConversation({
  code,
  origin,
  lookup,
  navigate,
  getDetails,
  focusPlace,
  filterCategory,
  startTour,
  status,
  ready,
  ended,
}: Conversation) {
  const controller = new AbortController();
  const tools = createMapTools(origin, lookup, { getDetails, focusPlace, filterCategory, startTour });
  let context: AudioContext | undefined;
  let stream: MediaStream | undefined;
  let socket: WebSocket | undefined;
  let capture: AudioWorkletNode | undefined;
  let transcript = "";
  let nextAudio = 0;
  let muted = false;
  const playing = new Set<AudioBufferSourceNode>();
  let timer = window.setTimeout(() => end("Connection timed out. Try again."), 30000);

  function silence() {
    for (const source of playing) source.stop();
    playing.clear();
    nextAudio = 0;
  }

  function stop() {
    controller.abort();
    clearTimeout(timer);
    silence();
    capture?.port.close();
    capture?.disconnect();
    stream?.getTracks().forEach(track => track.stop());
    socket?.close();
    if (context && context.state !== "closed") void context.close();
  }

  function end(reason: string) {
    if (controller.signal.aborted) return;
    stop();
    ended(reason);
  }

  // Gemini outputs mono 24 kHz signed PCM. Schedule adjacent chunks without gaps.
  function play(audio: AudioContext, data: string) {
    const bytes = Uint8Array.from(atob(data), char => char.charCodeAt(0));
    const pcm = new Int16Array(bytes.buffer);
    if (!pcm.length) return;
    const buffer = audio.createBuffer(1, pcm.length, 24000);
    const samples = buffer.getChannelData(0);
    for (let i = 0; i < pcm.length; i++) samples[i] = pcm[i] / 32768;
    const source = audio.createBufferSource();
    source.buffer = buffer;
    source.connect(audio.destination);
    source.onended = () => playing.delete(source);
    playing.add(source);
    nextAudio = Math.max(nextAudio, audio.currentTime);
    source.start(nextAudio);
    nextAudio += buffer.duration;
  }

  function receive(event: LiveEvent, ws: WebSocket, audio: AudioContext) {
    if (event.error) return end("Gemini couldn’t process this session. Try again.");
    if (event.setupComplete && stream && capture) {
      clearTimeout(timer);
      timer = window.setTimeout(() => end("90-second chat ended."), 90000);
      audio.createMediaStreamSource(stream).connect(capture);
      capture.connect(audio.destination);
      ready();
      status("");
    }
    const content = event.serverContent;
    if (content?.interrupted) {
      silence();
      transcript = "";
      status("");
    }
    for (const { inlineData } of content?.modelTurn?.parts ?? []) {
      if (inlineData?.mimeType.startsWith("audio/pcm")) play(audio, inlineData.data);
    }
    if (content?.outputTranscription?.text) {
      transcript += content.outputTranscription.text;
      status(transcript);
    }
    if (content?.turnComplete) transcript = "";
    if (event.toolCall) {
      const functionResponses = [];
      for (const { id, name, args } of event.toolCall.functionCalls) {
        const result = tools(name, args ?? {});
        if ("destination" in result && typeof result.destination === "string") {
          stop();
          navigate(result.destination);
          return;
        }
        functionResponses.push({ id, name, response: result });
      }
      ws.send(JSON.stringify({ toolResponse: { functionResponses } }));
    }
  }

  async function connect() {
    const audio = new AudioContext({ sampleRate: 16000 });
    context = audio;
    await audio.resume();
    await audio.audioWorklet.addModule("/voice-capture.js");
    if (controller.signal.aborted) return;
    stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, channelCount: 1 } });
    if (controller.signal.aborted) return stop();
    const response = await fetch("/api/realtime", {
      method: "POST", signal: controller.signal,
      headers: { Authorization: "Bearer " + code },
    });
    if (response.status === 403) return end("Check your pilot access code.");
    if (response.status === 429) return end("Voice limit reached. Please try later.");
    if (!response.ok) return end("Gemini unavailable. Try campus search instead.");
    const { token, model } = await response.json();
    if (controller.signal.aborted) return;

    const ws = new WebSocket(endpoint + "?access_token=" + encodeURIComponent(token));
    socket = ws;
    ws.binaryType = "arraybuffer";
    capture = new AudioWorkletNode(audio, "voice-capture");
    capture.port.onmessage = ({ data }) => {
      if (muted || ws.readyState !== WebSocket.OPEN || ws.bufferedAmount > 64000) return;
      const encoded = btoa(String.fromCharCode(...new Uint8Array(data)));
      ws.send(JSON.stringify({ realtimeInput: { audio: { mimeType: "audio/pcm;rate=16000", data: encoded } } }));
    };
    ws.onopen = () => ws.send(JSON.stringify({ setup: { model } }));
    ws.onclose = () => end("Gemini disconnected. Try again or use campus search.");
    ws.onmessage = ({ data }) => {
      if (controller.signal.aborted) return;
      try {
        receive(JSON.parse(typeof data === "string" ? data : new TextDecoder().decode(data)), ws, audio);
      } catch {
        end("Couldn’t process the voice reply. Try again.");
      }
    };
  }

  void connect().catch(error => end(error.name === "NotAllowedError"
    ? "Allow microphone access to start voice chat." : "Couldn’t connect. Try campus search instead."));
  return {
    stop,
    setMuted(value: boolean) {
      muted = value;
      stream?.getAudioTracks().forEach(track => { track.enabled = !value; });
      if (value && socket?.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ realtimeInput: { audioStreamEnd: true } }));
      }
    },
  };
}
