import { useState } from 'react'
import { api, type DataInfo, type Model, type OnnxModel, type PictureModels, type SpeechModels } from '../../api'
import { chatFirst } from '../../util'
import { isOnnx } from '../models/models'

/** The models that can be used, the selected one, and what is known about the server they are on. */
export function useModels() {
  const [models, setModels] = useState<Model[]>([]) // of Ollama
  const [onnxModels, setOnnxModels] = useState<OnnxModel[]>([]) // never for a chat
  const [pictureModels, setPictureModels] = useState<PictureModels>({ models: [], lacking: '', ready: true })
  const [speechModels, setSpeechModels] = useState<SpeechModels>({ models: [], lacking: '' })
  const [model, setModel] = useState<string>('')
  const [modelsError, setModelsError] = useState<string | null>(null)
  const [ollamaWarning, setOllamaWarning] = useState<string | null>(null)
  const [dataInfo, setDataInfo] = useState<DataInfo | null>(null) // where the models are, among others

  const currentModel = models.find(m => m.name === model)
  const caps = currentModel?.capabilities ?? []
  // Ollama before 0.30 lists no capabilities at all, so keep the thinking control for those.
  const canThink = caps.length === 0 || caps.includes('thinking')
  const elsewhere = dataInfo && !dataInfo.models_on_this_computer ? dataInfo.model_host : '' // another computer

  /** Those that Asthra downloads and runs itself. */
  const loadKeptModels = () => {
    api.pictureModels().then(setPictureModels).catch(() => {})
    api.speechModels().then(setSpeechModels).catch(() => {})
  }

  /** `moved`: the models come from another server, so the selected one may not be there. */
  async function loadModels(moved = false) {
    loadKeptModels()
    void api.dataInfo().then(setDataInfo).catch(() => {})
    // An Ollama with known flaws is pointed out; it does not stop the chat.
    void api.health().then(({ ollama }) => setOllamaWarning(ollama?.outdated
      ? `Ollama ${ollama.version} has known security flaws. Update it to ${ollama.minimum} or newer.`
      : null)).catch(() => {})
    try {
      const all = await api.models()
      setOnnxModels(all.filter(isOnnx))
      const ms = chatFirst(all.filter(m => !isOnnx(m)))
      setModels(ms)
      setModelsError(null)
      setModel(prev => (prev && (!moved || ms.some(m => m.name === prev)) ? prev : ms[0]?.name || ''))
    } catch (e: any) {
      if (moved) setModels([]) // the old server's
      setModelsError(e.message)
      void api.onnxModels().then(setOnnxModels).catch(() => {}) // they do not need Ollama
    }
  }

  return {
    models, onnxModels, pictureModels, speechModels, loadKeptModels, model, setModel, currentModel, caps, canThink, modelsError, loadModels,
    ollamaWarning, dismissOllamaWarning: () => setOllamaWarning(null), dataInfo, elsewhere,
  }
}
