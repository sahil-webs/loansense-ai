import { useEffect, useState } from "react";

/**
 * Seconds since `running` became true. Shown while the AI writes, instead of a spinner: a spinner redraws the page
 * 60 times a second, and on a computer without a graphics card that made the AI many times slower.
 */
export function useSeconds(running: boolean): number {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    if (!running) return;
    setSeconds(0);
    const timer = setInterval(() => setSeconds((now) => now + 1), 1000);
    return () => clearInterval(timer);
  }, [running]);
  return seconds;
}
