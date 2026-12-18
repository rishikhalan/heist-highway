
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

## Day 4

Today, we worked on adding a story to the beginning of Heist Highway. We wanted players to understand what was happening before they started driving.

The story is about a bank robbery. The player and their crew have just stolen one million dollars from First City Bank, but the alarm goes off and the police are alerted. Now, they have to escape without getting caught.

We also added a short opening scene to show what happened. The robbers run out of the bank with bags of money, the alarm starts flashing, and police cars arrive. We added text on the screen to help tell the story.

We also made it possible for players to skip the opening scene if they want to start playing straight away.

Overall, this made the game feel more complete and gave players a reason to understand why they are being chased by the police.


## Day 5

## Day 5 – Improving the City and Police Chase

Today, I spent time improving the city in Heist Highway and making the police chase more interesting. One of the main things I worked on was the design of the roads and buildings. I wanted the city to look more detailed and realistic instead of feeling like a simple map with roads and buildings placed around it. I made improvements to the road layout and the appearance of the buildings to make the environment look better while driving around.

I also created a new function called building_ahead. The purpose of this function is to check whether there is a building in front of a police car. This is important because I wanted to improve the way police cars appear in the game. Without checking their surroundings, they could spawn in awkward places, such as right next to a building or somewhere that makes it difficult for them to chase the player. The new function helps the game check the area before deciding where to spawn the police cars.

Another thing I worked on was adding more police cars to the chase. I wanted the game to feel more challenging as the player tries to escape. Having more police vehicles makes the chase feel busier and gives the player more obstacles to deal with. It also makes the game feel less predictable, because the player has to pay attention to more than just one or two police cars.

Overall, today was mainly about making the game feel more complete. I improved the appearance of the city, worked on making police spawning smarter and added more police cars to make the gameplay more challenging. These changes help make the world feel more alive and make escaping from the police a bigger challenge.






