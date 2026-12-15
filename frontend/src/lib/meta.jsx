import { createContext, useContext, useEffect, useState } from "react";
import { api } from "./api";

const MetaContext = createContext({ categories: [], locations: [], aiEnabled: false });

export function MetaProvider({ children }) {
  const [meta, setMeta] = useState({ categories: [], locations: [], aiEnabled: false });
  useEffect(() => { api("/meta").then((r) => setMeta(r.data)).catch(() => {}); }, []);
  return <MetaContext.Provider value={meta}>{children}</MetaContext.Provider>;
}

export const useMeta = () => useContext(MetaContext);
