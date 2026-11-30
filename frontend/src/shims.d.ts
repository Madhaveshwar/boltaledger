// Minimal typings so `npm run typecheck` works offline. Once `npm install` has fetched
// @types/react and @types/react-dom (listed in package.json), delete this file for full typing.
declare module "react" {
  export interface Context<T> { Provider: any; Consumer: any; _t?: T }
  export function useState<S>(init: S | (() => S)): [S, (v: S | ((p: S) => S)) => void];
  export function useEffect(fn: () => void | (() => void), deps?: any[]): void;
  export function useRef<T>(init: T): { current: T };
  export function useRef<T>(init: null): { current: T | null };
  export function useMemo<T>(fn: () => T, deps: any[]): T;
  export function useCallback<T extends (...a: any[]) => any>(fn: T, deps: any[]): T;
  export function createContext<T>(v: T): Context<T>;
  export function useContext<T>(c: Context<T>): T;
}
declare module "react/jsx-runtime";
declare module "react-dom/client";
declare module "react-icons/lu";
declare module "*.css";
declare namespace JSX { interface IntrinsicElements { [tag: string]: { [attr: string]: any; onClick?: (e: any) => void; onChange?: (e: any) => void; onSubmit?: (e: any) => void; onKeyDown?: (e: any) => void; onMouseDown?: (e: any) => void; onMouseEnter?: (e: any) => void; onMouseLeave?: (e: any) => void; onMouseMove?: (e: any) => void; onFocus?: (e: any) => void; onInput?: (e: any) => void } } interface IntrinsicAttributes { key?: any } interface Element {} }
interface Window { SpeechRecognition?: any; webkitSpeechRecognition?: any }
