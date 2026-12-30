# Offline showcase and future GitHub Pages hosting

Open [showcase/index.html](../showcase/index.html) directly from the checkout in a browser. No server is required. Do not serve the entire source checkout over HTTP: it may contain ignored secrets.

This folder contains only HTML, CSS and JavaScript. There is no install, API client, network fetch, model or database. All scenarios and responses are scripted. Reset or reload discards in-memory changes. Local checkout links open the README and diagrams. On the intended GitHub Pages hostname, links target the approved GitHub source repository on main. Verify them after source publication; they are not yet live.

For a future separately approved Pages release, publish just this directory at the root of a dedicated Pages branch with relative asset paths. Never upload the working directory, runtime credentials or customer data. Never point this demo at visitors' localhost or relax API security. No deployment workflow is included.
