// Vite's `?raw` imports: the file's text (used to load the contracts in docs/contracts/).
declare module "*?raw" {
  const content: string;
  export default content;
}
