/** Plain-language guide to the five roles. Shown on /how-it-works and kept in step with docs/USER_GUIDE.md. */
export type RoleGuide = {
  id: "citizen" | "supervisor" | "worker" | "driver" | "administrator"
  name: string
  tagline: string
  who: string
  getsAccount: string
  screens: string[]
  responsibilities: string[]
  steps: { title: string; text: string }[]
  cannot: string[]
}

export const ROLE_GUIDES: RoleGuide[] = [
  {
    id: "citizen",
    name: "Citizen",
    tagline: "Sees the waste and reports it.",
    who: "Anyone living in or visiting Bengaluru.",
    getsAccount: "Creates their own free account on the Register page.",
    screens: ["Home", "Report waste", "My reports"],
    responsibilities: [
      "Send a clear photo and the right location.",
      "Answer if the supervisor asks for more details.",
      "Say whether the spot is really clean after the cleanup.",
    ],
    steps: [
      { title: "Take a photo", text: "Tap Report waste and take or choose a photo of the waste." },
      { title: "Mark the spot", text: "Use your location or tap the map. You can also search a street name." },
      { title: "Add details (optional)", text: "Pick the type of waste and how big the pile is, and add a note if it helps." },
      { title: "Send and track", text: "You get a reference number. My reports shows Received, Accepted, Cleanup assigned and Cleaned." },
      { title: "Check the result", text: "When it's cleaned you see before and after photos. Tap Yes, it's clean or Still dirty." },
    ],
    cannot: ["See other people's reports or photos.", "Assign crews or close reports."],
  },
  {
    id: "supervisor",
    name: "Supervisor",
    tagline: "Decides what happens and checks the work.",
    who: "The person in charge of cleanups for the city or an area.",
    getsAccount: "Created by the administrator.",
    screens: ["Today", "Reports", "Cleanups", "Team"],
    responsibilities: [
      "Review new reports quickly.",
      "Send a worker, plus a driver and vehicle when the pile is big.",
      "Approve the work only when the after photo shows a clean spot.",
      "Keep the team list right: who is on duty and which vehicles can go out.",
    ],
    steps: [
      { title: "Open Today", text: "The Needs you list shows new reports, finished work to approve and cleanups that need someone new." },
      { title: "Review a report", text: "Look at the photo and map. If it repeats a nearby report, tap Same spot to merge it." },
      { title: "Accept and assign", text: "The app suggests a worker, and a vehicle if needed. Change anything, then tap Assign cleanup." },
      { title: "Or ask, or close", text: "Ask for details if the photo is unclear, or close the report with a reason the citizen will see." },
      { title: "Approve", text: "When the worker sends the after photo, compare before and after. Approve, or send it back with a note. If a vehicle was sent, approve once the driver has collected." },
    ],
    cannot: ["Create staff accounts or vehicles. The administrator does that."],
  },
  {
    id: "worker",
    name: "Worker",
    tagline: "Cleans the spot.",
    who: "A sanitation worker on the cleanup team.",
    getsAccount: "Created by the administrator.",
    screens: ["My jobs"],
    responsibilities: [
      "Go to each assigned spot and clear it.",
      "Wear gloves and safety gear, especially for sanitary or hazardous waste.",
      "Take an honest after photo from the same angle.",
      "Tell the supervisor straight away if you can't do a job.",
    ],
    steps: [
      { title: "Open My jobs", text: "Today's cleanups are listed with the photo, the place and any instructions." },
      { title: "Get there", text: "Tap Get directions to open the spot in Google Maps, then tap I'm starting this cleanup." },
      { title: "Clean", text: "Clear the waste. If a vehicle is coming, leave the bags ready for the driver." },
      { title: "Send the after photo", text: "Tap Finished: add after photo, take a photo of the clean spot, add a note if needed and send it for approval." },
      { title: "Can't do it?", text: "Tap Can't do this cleanup and give a reason. It goes back to the supervisor." },
    ],
    cannot: ["See jobs given to other workers.", "Approve their own work."],
  },
  {
    id: "driver",
    name: "Driver",
    tagline: "Takes the waste away.",
    who: "The driver of a collection vehicle.",
    getsAccount: "Created by the administrator, who also links them to a vehicle.",
    screens: ["My route", "My vehicle"],
    responsibilities: [
      "Collect every pickup on the route.",
      "Mark each stop as collected only after loading the waste.",
      "Report breakdowns or problems with the vehicle immediately.",
    ],
    steps: [
      { title: "Open My route", text: "Your pickups are already put in a sensible order, shortest trip first." },
      { title: "Start the route", text: "Tap Start route in Google Maps to get turn-by-turn directions for all stops." },
      { title: "Collect", text: "At each stop, load the waste and tap Collected." },
      { title: "Vehicle trouble?", text: "On My vehicle, tap Report a problem. The vehicle is marked under repair and its pickups go back to the supervisor to reassign." },
    ],
    cannot: ["Change who is assigned.", "Mark a cleanup as finished. That is the worker's and supervisor's job."],
  },
  {
    id: "administrator",
    name: "Administrator",
    tagline: "Sets up the people and vehicles.",
    who: "The person who runs the system.",
    getsAccount: "Set up when the system is installed.",
    screens: ["Overview", "People", "Vehicles"],
    responsibilities: [
      "Create accounts for supervisors, workers and drivers.",
      "Add vehicles and set each one's usual driver.",
      "Deactivate accounts of people who leave.",
    ],
    steps: [
      { title: "Check the overview", text: "See how many people, vehicles and reports there are at a glance." },
      { title: "Add staff", text: "On People, tap Add staff member. Enter a name, email, role and a temporary password to share with them." },
      { title: "Add vehicles", text: "On Vehicles, add the registration number and type, and pick the usual driver." },
      { title: "Keep it tidy", text: "Change roles, mark vehicles retired and deactivate accounts that are no longer used." },
    ],
    cannot: ["Nothing is hidden from the administrator, but day-to-day decisions are left to the supervisor."],
  },
]

export const JOURNEY = [
  { who: "Citizen", text: "Reports waste with a photo and a pin." },
  { who: "Supervisor", text: "Accepts it and assigns a worker, plus a driver and vehicle if needed." },
  { who: "Worker", text: "Cleans the spot and sends an after photo." },
  { who: "Driver", text: "Collects the waste if a vehicle was sent." },
  { who: "Supervisor", text: "Checks the after photo and approves." },
  { who: "Citizen", text: "Sees before and after, and confirms it's clean." },
]
