// オフラインAI：本物の小さいAIを、画面とは別の場所（ワーカー）で動かす。画面がかたまらないようにするため。
import { WebWorkerMLCEngineHandler } from "./web-llm.js";
const handler = new WebWorkerMLCEngineHandler();
self.onmessage = (msg) => { handler.onmessage(msg); };
