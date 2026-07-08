import { useState, useCallback, useRef, useEffect } from 'react';
import { useSpeech } from './useSpeech';
import {
  claudeTurn,
  synthesizeSpeech,
  fetchClaudeSession,
  resetClaudeSession,
  fetchTtsHealth,
} from '../lib/api';

export type VoiceLoopState =
  | 'idle'
  | 'recording'
  | 'transcribing'
  | 'thinking'
  | 'speaking';

export interface VoiceTurn {
  role: 'user' | 'assistant';
  text: string;
  audioUrl?: string;
  isError?: boolean;
}

const STILL_WORKING_MS = 12000;

export function useVoiceLoop() {
  const speech = useSpeech();
  const [state, setState] = useState<VoiceLoopState>('idle');
  const [turns, setTurns] = useState<VoiceTurn[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [workspace, setWorkspace] = useState('');
  const [sessionId, setSessionId] = useState('');
  const [ttsAvailable, setTtsAvailable] = useState(false);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const workingTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const newSessionFlagRef = useRef(false);

  useEffect(() => {
    fetchTtsHealth()
      .then((h) => setTtsAvailable(h.available))
      .catch(() => setTtsAvailable(false));
    fetchClaudeSession()
      .then((s) => {
        setWorkspace(s.workspace);
        setSessionId(s.session_id);
      })
      .catch(() => {});
    return () => {
      stopAudio();
      if (workingTimerRef.current) clearTimeout(workingTimerRef.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const stopAudio = () => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
  };

  const playBlob = useCallback((blob: Blob): Promise<void> => {
    return new Promise((resolve) => {
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      audioRef.current = audio;
      audio.onended = () => {
        resolve();
      };
      audio.onerror = () => resolve();
      audio.play().catch(() => resolve());
    });
  }, []);

  const speakCue = useCallback(
    async (text: string) => {
      try {
        const blob = await synthesizeSpeech(text);
        // Don't await playback for cues; don't track in audioRef so the
        // real reply can't be cancelled by a cue.
        const url = URL.createObjectURL(blob);
        const audio = new Audio(url);
        audio.onended = () => URL.revokeObjectURL(url);
        audio.play().catch(() => {});
      } catch {}
    },
    [],
  );

  const runTurn = useCallback(
    async (text: string) => {
      setError(null);
      setTurns((t) => [...t, { role: 'user', text }]);
      setState('thinking');

      workingTimerRef.current = setTimeout(() => {
        speakCue('Still working on it.');
      }, STILL_WORKING_MS);

      try {
        const result = await claudeTurn(text, {
          workspace: workspace || undefined,
          newSession: newSessionFlagRef.current,
        });
        newSessionFlagRef.current = false;
        if (workingTimerRef.current) clearTimeout(workingTimerRef.current);
        setSessionId(result.session_id);

        let audioUrl: string | undefined;
        if (ttsAvailable && result.speech_text) {
          setState('speaking');
          try {
            const blob = await synthesizeSpeech(result.speech_text);
            audioUrl = URL.createObjectURL(blob);
            setTurns((t) => [
              ...t,
              { role: 'assistant', text: result.reply, audioUrl, isError: result.is_error },
            ]);
            await playBlob(blob);
            setState('idle');
            return;
          } catch {
            // TTS failed -- fall through to text-only
          }
        }
        setTurns((t) => [
          ...t,
          { role: 'assistant', text: result.reply, audioUrl, isError: result.is_error },
        ]);
        setState('idle');
      } catch (err) {
        if (workingTimerRef.current) clearTimeout(workingTimerRef.current);
        const msg = err instanceof Error ? err.message : 'Turn failed';
        setError(msg);
        setTurns((t) => [...t, { role: 'assistant', text: msg, isError: true }]);
        setState('idle');
      }
    },
    [workspace, ttsAvailable, playBlob, speakCue],
  );

  const handleMicClick = useCallback(async () => {
    if (state === 'recording') {
      try {
        setState('transcribing');
        const text = await speech.stopRecording();
        if (text.trim()) {
          await runTurn(text.trim());
        } else {
          setState('idle');
        }
      } catch {
        setState('idle');
      }
    } else if (state === 'idle') {
      stopAudio();
      await speech.startRecording();
      setState('recording');
    }
  }, [state, speech, runTurn]);

  const interrupt = useCallback(() => {
    stopAudio();
    if (state === 'speaking') setState('idle');
  }, [state]);

  const newSession = useCallback(async () => {
    stopAudio();
    try {
      await resetClaudeSession();
    } catch {}
    newSessionFlagRef.current = true;
    setSessionId('');
    setTurns([]);
  }, []);

  const sendText = useCallback(
    async (text: string) => {
      if (state !== 'idle' || !text.trim()) return;
      await runTurn(text.trim());
    },
    [state, runTurn],
  );

  return {
    state,
    turns,
    error,
    workspace,
    setWorkspace,
    sessionId,
    ttsAvailable,
    sttAvailable: speech.available,
    handleMicClick,
    interrupt,
    newSession,
    sendText,
  };
}
