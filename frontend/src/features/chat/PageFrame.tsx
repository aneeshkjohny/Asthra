import { withPreviewPolicy } from './artifact'

/** A page that a model wrote. Its script runs, but it can reach neither the network nor this app. */
export function PageFrame({ title, html }: { title: string; html: string }) {
  return <iframe className="artifact-frame" title={title} sandbox="allow-scripts allow-forms" srcDoc={withPreviewPolicy(html)} />
}
