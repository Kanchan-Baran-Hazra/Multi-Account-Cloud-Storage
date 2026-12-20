import { useEffect, useRef } from "react";

// Calls fn every `ms` while `active` is true.
export default function usePolling(fn, ms, active) {
  const saved = useRef(fn);
  saved.current = fn;
  useEffect(() => {
    if (!active) return;
    const id = setInterval(() => saved.current(), ms);
    return () => clearInterval(id);
  }, [ms, active]);
}
