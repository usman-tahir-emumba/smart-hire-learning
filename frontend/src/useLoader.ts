import { useCallback, useEffect, useRef, useState } from "react";

export interface LoaderState<Data> {
  data: Data | null;
  error: unknown;
  isLoading: boolean;
  reload: () => void;
  setData: (data: Data) => void;
}

export function useLoader<Data>(load: () => Promise<Data>, dependencies: unknown[]): LoaderState<Data> {
  const [data, setData] = useState<Data | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [reloadCount, setReloadCount] = useState(0);
  const latestLoad = useRef(load);
  latestLoad.current = load;

  useEffect(() => {
    let cancelled = false;
    setIsLoading(true);
    setError(null);
    latestLoad
      .current()
      .then((result) => {
        if (!cancelled) setData(result);
      })
      .catch((failure) => {
        if (!cancelled) {
          setError(failure);
          setData(null);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [...dependencies, reloadCount]);

  const reload = useCallback(() => setReloadCount((count) => count + 1), []);
  return { data, error, isLoading, reload, setData };
}
