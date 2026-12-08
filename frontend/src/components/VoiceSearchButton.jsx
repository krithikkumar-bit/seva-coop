import { useEffect, useRef, useState } from "react";
import { Mic, MicOff } from "lucide-react";
import { useLang } from "../i18n";
import { isSpeechRecognitionSupported, startVoiceRecognition } from "../lib/voice";
import { useToast } from "./ui";
import { cn } from "../lib/cn";

export default function VoiceSearchButton({ onTranscript, className = "", compact = true }) {
  const { lang, tr } = useLang();
  const { toast } = useToast();
  const [listening, setListening] = useState(false);
  const recRef = useRef(null);

  useEffect(() => {
    return () => {
      try {
        recRef.current?.stop?.();
      } catch {}
    };
  }, []);

  const toggle = () => {
    if (listening) {
      try {
        recRef.current?.stop?.();
      } catch {}
      setListening(false);
      return;
    }
    if (!isSpeechRecognitionSupported()) {
      toast(tr("Voice search requires Chrome or Edge browser with microphone access."), "error");
      return;
    }
    setListening(true);
    recRef.current = startVoiceRecognition({
      lang,
      onResult: (txt) => {
        onTranscript?.(txt);
      },
      onError: () => {
        setListening(false);
      },
      onEnd: () => {
        setListening(false);
      },
    });
  };

  return (
    <button
      type="button"
      onClick={toggle}
      aria-label={tr("Voice Search")}
      title={listening ? tr("Listening... Click to stop") : tr("Speak in your language")}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg transition",
        compact ? "p-1.5" : "px-2.5 py-1.5 text-xs font-semibold border border-neutral-300 bg-white",
        listening
          ? "bg-rose-50 text-rose-600 ring-2 ring-rose-300 animate-pulse"
          : "text-neutral-500 hover:bg-neutral-100 hover:text-neutral-900",
        className
      )}
    >
      {listening ? <MicOff className="h-3.5 w-3.5" /> : <Mic className="h-3.5 w-3.5" />}
      {!compact && <span>{listening ? tr("Listening...") : tr("Voice")}</span>}
    </button>
  );
}
