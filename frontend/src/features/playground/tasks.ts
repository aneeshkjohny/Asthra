import type { Model, RunInput } from '../../api'
import type { IconName } from '../../Icon'
import { readsPages } from '../../util'
import { extractArtifact, type Artifact } from '../chat/artifact'

export type TaskId = RunInput['task']

export interface Task {
  id: TaskId
  name: string
  icon: IconName
  group: string
  /** What a model must be able to do, in the words of Ollama or of ONNX models, and what to say if none can. */
  needs: string
  lacking: string
  /** It takes one or more pictures and no text, and shows what is in them. For ONNX models. */
  finds?: boolean
  /** It makes pictures or a video. Asthra runs its models itself too, and it goes on when the page is closed. */
  draws?: boolean
  /** It takes a sound and no text. For models that Asthra runs itself. */
  hears?: boolean
  /** The name of the text that the model gets, and an example of it. */
  input?: string
  placeholder?: string
  /** What a low and a high temperature are good for. */
  creativity?: string
  start: { title: string; about: string; examples: { name: string; text: string }[] }
}

const sentences = (...texts: string[]) => texts.map(text => ({ name: text, text }))

/** The kinds of tests. One is listed here only when it works. */
export const TASKS: Task[] = [
  {
    id: 'make', name: 'Generate Code', icon: 'code', group: 'Code',
    needs: 'completion', lacking: 'None of your models can write code.',
    input: 'What to Build', placeholder: 'Describe a small page…',
    creativity: 'Low for code that works, high for more surprising pages (the temperature).',
    start: {
      title: 'See What a Model Builds',
      about: 'Describe a small page. The model writes its code, and the page opens here for you to try.',
      examples: sentences(
        'A tip calculator. It asks for the bill, the tip and the number of people, and shows what each person pays.',
        'A quiz with five questions about the planets, which counts the right answers.',
        'A to-do list where I can add tasks, tick them off and remove them.',
        'A clock that shows the time in London, New York and Tokyo.',
      ),
    },
  },
  {
    id: 'review', name: 'Review Code', icon: 'review', group: 'Code',
    needs: 'completion', lacking: 'None of your models can review code.',
    input: 'Code to Review', placeholder: 'Write or paste your code…',
    creativity: 'Low for much the same comments each time, high for more varied ones (the temperature).',
    start: {
      title: 'See What a Model Finds',
      about: 'The comments of the model appear below the lines they are about. Your files are not changed.',
      examples: [
        { name: 'An average that fails for an empty list', text: `def average(prices):
    total = 0
    for price in prices:
        total += price
    return total / len(prices)


print(average([12.5, 8.0]))
` },
        { name: 'A search that lets anyone read the database', text: `import sqlite3


def find_user(name):
    db = sqlite3.connect("shop.db")
    query = "SELECT * FROM users WHERE name = '" + name + "'"
    return db.execute(query).fetchone()
` },
        { name: 'A function that says it is done too early', text: `async function saveAll(orders) {
  orders.forEach(async order => {
    await save(order)
  })
  console.log('All orders are saved')
}
` },
        { name: 'Good code, which needs no comments', text: `def is_leap_year(year: int) -> bool:
    """Whether February has 29 days in this year."""
    return year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
` },
      ],
    },
  },
  {
    id: 'draw', name: 'Generate Pictures', icon: 'draw', group: 'Create', draws: true,
    needs: 'pictures', lacking: 'None of your models can make pictures. Search for one on Hugging Face, such as "z-image turbo".',
    input: 'Description', placeholder: 'Describe a picture…',
    start: {
      title: 'See What a Model Paints',
      about: 'Describe a picture, and the model makes it. Give the same description to two models to compare them.',
      examples: sentences(
        'A red fox reading a newspaper in front of a bakery, early morning light, photo.',
        'A shop window with a sign that says "OPEN AT SEVEN".',
        'A watercolour of a small harbour in the rain, seen from above.',
        'Three glass bottles on a wooden table: a red one, a blue one and a green one.',
      ),
    },
  },
  {
    id: 'film', name: 'Generate Video', icon: 'film', group: 'Create', draws: true,
    needs: 'video', lacking: 'None of your models can make video. Search for one on Hugging Face, such as "wan 2.1 1.3b".',
    input: 'Description', placeholder: 'Describe what happens…',
    start: {
      title: 'See What a Model Films',
      about: 'Describe a short scene, and the model makes a video of it, without sound. This can take many minutes.',
      examples: sentences(
        'A red fox walks through a snowy forest, slowly, seen from the side.',
        'Waves roll onto a beach at sunset, the camera does not move.',
        'A paper boat floats down a small stream in the rain, close up.',
        'A cat on a window sill turns its head and looks into the camera.',
      ),
    },
  },
  {
    id: 'picture', name: 'Ask About a Picture', icon: 'image', group: 'Understand',
    needs: 'vision', lacking: 'None of your models can look at pictures.',
    input: 'Question', placeholder: 'What is in this picture?',
    creativity: 'Low for sober answers, high for more imaginative ones (the temperature).',
    start: {
      title: 'See What a Model Sees',
      about: 'Choose a picture and ask something about it. The answer appears beside the picture.',
      examples: sentences(
        'What is in this picture? List everything you can see.',
        'Write down all the text in this picture.',
        'How many people are in this picture?',
        'What does this chart show, and what are its highest and lowest values?',
      ),
    },
  },
  {
    id: 'detect', name: 'Detect Objects', icon: 'detect', group: 'Understand', finds: true,
    needs: 'detect', lacking: 'None of your models can detect objects. Add one as an ONNX file. If you have done so, edit it to say what it does.',
    start: {
      title: 'See What a Model Finds',
      about: 'Choose one or more pictures. The model puts a frame around each object that it knows, and says how certain it is.',
      examples: [],
    },
  },
  {
    id: 'outline', name: 'Outline Objects', icon: 'outline', group: 'Understand', finds: true,
    needs: 'outline', lacking: 'None of your models can outline objects. Add one as an ONNX file. If you have done so, edit it to say what it does.',
    start: {
      title: 'See the Shapes That a Model Finds',
      about: 'Choose one or more pictures. The model shows the shape of each object that it knows, or what each part of the picture is.',
      examples: [],
    },
  },
  {
    id: 'depth', name: 'Estimate Depth', icon: 'depth', group: 'Understand', finds: true,
    needs: 'depth', lacking: 'None of your models can estimate depth. Add one as an ONNX file. If you have done so, edit it to say what it does.',
    start: {
      title: 'See What a Model Takes for Near and Far',
      about: 'Choose one or more pictures. The model says how far away everything in them is, and the colours show it on the picture.',
      examples: [],
    },
  },
  {
    id: 'transcribe', name: 'Transcribe Speech', icon: 'mic', group: 'Understand', hears: true,
    needs: 'transcribe', lacking: 'None of your models can transcribe speech. Search for one on Hugging Face, such as "whisper base".',
    start: {
      title: 'See What a Model Hears',
      about: 'Open a sound file, or record yourself. The model writes down what is said, and you can click a sentence to hear it.',
      examples: [],
    },
  },
]

export const taskOf = (id: TaskId): Task => TASKS.find(t => t.id === id)!

/** The models that a test can be run with. An old Ollama does not say what its models can do. */
export function suitedTo<T extends Pick<Model, 'capabilities' | 'program'>>(task: Task, models: T[]): T[] {
  const unknown = (m: T) => m.capabilities.length === 0 && m.program !== 'onnx'
  return models.filter(m => !readsPages(m) && (unknown(m) || m.capabilities.includes(task.needs)))
}

/** The page in a reply, also while it is being written. Null if there is none that can be shown. */
export function pageIn(reply: string): Artifact | null {
  // Some models forget to put the page into a code block.
  const bare = /^\s*<(!doctype|html)[\s>]/i.test(reply)
  const page = extractArtifact(bare ? `~~~~html\n${reply}\n~~~~` : reply)
  return page?.html ? page : null
}

export function describeTime(seconds: number): string {
  if (seconds < 9.95) return `${seconds.toFixed(1)} s`
  const whole = Math.round(seconds)
  return whole < 60 ? `${whole} s` : `${Math.floor(whole / 60)} min ${whole % 60} s`
}

export const timeOf = (time: string, locale?: string) =>
  new Date(time).toLocaleTimeString(locale, { hour: '2-digit', minute: '2-digit' })

/** The day of a time, in the words that one would use on the day `now`. */
export function dayOf(time: string, now = new Date(), locale?: string): string {
  const then = new Date(time)
  const yesterday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1)
  if (then.toDateString() === now.toDateString()) return 'Today'
  if (then.toDateString() === yesterday.toDateString()) return 'Yesterday'
  const year = then.getFullYear() === now.getFullYear() ? undefined : 'numeric'
  return then.toLocaleDateString(locale, { weekday: 'long', day: 'numeric', month: 'long', year })
}

/** What was made on the same day together, in the same order. */
export function byDay<T extends { created_at: string }>(items: T[], now?: Date, locale?: string): [day: string, items: T[]][] {
  const days = new Map<string, T[]>()
  for (const item of items) {
    const day = dayOf(item.created_at, now, locale)
    days.set(day, [...(days.get(day) ?? []), item])
  }
  return [...days]
}
