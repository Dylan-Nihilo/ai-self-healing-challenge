import { useEffect, useRef } from 'react';

/** Run `callback` now and then every `intervalMs` until the component unmounts. */
export function usePolling(callback: () => void, intervalMs: number) {
  const timer = useRef<number | undefined>(undefined);

  useEffect(() => {
    callback();
    timer.current = window.setInterval(callback, intervalMs);
  }, [callback, intervalMs]);

  useEffect(() => () => window.clearInterval(timer.current), []);
}
