
## DAY 1

When we wanted to make Heist Highway playable on a webpage to collect user feedback, we used ChatGPT to find out ways to do this. We installed Pygbag, generated the necessary web files, and troubleshooted several technical problems, including SSL certificate verification errors, Python compatibility considerations and local server port conflicts. It still doesn't work though😅. 

## Day 2
## **Day 2 – Fixing the Grey Screen and Getting the Game Running**

When we continued working on Heist Highway, we were still having trouble getting the game to load properly in the browser. Instead of showing the game, the browser displayed a grey screen. To figure out what was going wrong, we opened Chrome's Developer Console and looked through the error messages.

We found a few different errors:

- **CORS policy error:** The browser was blocking requests because they were coming from different origins.
- **Failed to fetch:** The browser couldn't download a file it needed to run the game.
- **BrowserFS not found:** A required file-system component wasn't loading properly.

After looking into these errors, we realised that the problem was related to the ports we were using. We had started Pygbag on port **8001**, but some of the resources were still trying to load from port **8000**.

Even though both ports were on our own computer, the browser treats them as different origins. This was causing the requests to be blocked and preventing the game from loading.

To fix this, we decided to use the same port for everything.

First, we stopped the Pygbag server by pressing `Control + C` in Terminal. Then, we checked which process was already using port 8000 by running:

```bash
lsof -nP -iTCP:8000 -sTCP:LISTEN
```

Once we found the process, we stopped it using its process ID:

```bash
kill PID
```

Next, we restarted Pygbag, this time using port 8000:

```bash
python3 -m pygbag --port 8000 .
```

We then opened `http://localhost:8000` in Chrome and refreshed the page.

**And finally, it worked!**

Instead of the grey screen, Heist Highway loaded successfully in the browser. After all the errors and troubleshooting from the previous day, we finally had a working web version of our game.


## Day 3

We worked on adding a shooting mechanic to the game, allowing the player to fire bullets at police cars. First, we gave the player's car a gun and added settings to control how much damage each bullet would cause and how quickly the gun could fire.

We then created a system to make the gun aim towards the mouse cursor, so the player could choose where to shoot. We also added the option to fire using the F key or the left mouse button.

Next, we programmed the bullets to travel across the map. They can damage police cars when they hit them, while buildings block their path. We also added sparks and small firing effects to make shooting feel more satisfying.

However, we discovered that the bullets weren't appearing on screen because, although the code could create and move them, the game wasn't actually drawing them. We fixed this by adding the missing drawing functions, allowing both the bullets and their firing effects to appear properly.