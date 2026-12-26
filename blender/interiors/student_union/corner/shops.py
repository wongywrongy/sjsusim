"""The ten businesses of Union Square. Names are parodies, a few letters away from a real chain
(owner, Dec 26), never the exact name; colours, lettering, emblems, dishes and prices are our own. One entry holds what the sign and
the menu board say (art.py draws them) and the colours stalls.py builds with. Prices are strings as painted."""

# id: name, font of the sign, line under it, colours (ground, ink, accent, paper of the menu, ink of the menu), font of the menu, panels [(title, [(dish, price)], foot)]
SHOPS = {
    "taco": dict(
        name="TACO BELLE", font="slab", tag="a bell for every order", bg="#a8432a", ink="#fdeecb", acc="#1f8a86", paper="#1d3b40", text="#fbeed3", menu="lexend",
        panels=[("TACOS", [("Carnitas in A Flat", "3.75"), ("Al Pastor Major", "3.95"), ("Carne Asada Sharp", "4.25"), ("Mushroom Minor", "3.50"), ("Fish (it's fine)", "4.50"), ("Just a Tortilla", "1.00")], "three make a chord"),
                ("BIG STUFF", [("12 O'Clock Burrito", "11.50"), ("Half-Past Burrito", "8.25"), ("Folded Quesadilla", "7.75"), ("Nachos for One (4)", "9.95"), ("Breakfast, All Day", "8.50")], "no judgment before noon"),
                ("SALSA", [("Syllabus Week", "mild"), ("Midterm", "medium"), ("Finals", "hot"), ("Group Project", "pain"), ("Guac: Yes, Extra", "2.25"), ("Horchata", "3.25")], "ring bell for napkins")]),
    "wok": dict(
        name="PANDER EXPRESS", font="cyklop", tag="two sides, no wrong turns", bg="#0f5c5e", ink="#ffd9a0", acc="#ff9a4d", paper="#0c2f31", text="#fff1da", menu="cuprum",
        panels=[("1  PICK A SIDE", [("Fried Rice", ""), ("Plain Rice", ""), ("Noodles", ""), ("Greens, For Mom", ""), ("Half and Half", "+0")], "you will pick noodles"),
                ("2  PICK A MAIN", [("Citrus Chicken", ""), ("Pepper Beef", ""), ("Tofu, Seriously Good", ""), ("Garlic Green Beans", ""), ("Walnut Shrimp", "+1.75"), ("Yesterday's Hero", "ask")], "one free sample. ONE."),
                ("3  PAY UP", [("Bowl: 1 main", "9.40"), ("Plate: 2 mains", "11.60"), ("Big Plate: 3 mains", "13.80"), ("Egg Roll", "2.40"), ("Fortune Cookie", "0.25")], "fortunes are non refundable")]),
    "halal": dict(
        name="THE HALAL GUISE", font="arvo", tag="worth the line since the line", bg="#2f5d3a", ink="#fff6e0", acc="#e0b13f", paper="#20382a", text="#fff6e0", menu="chivo",
        panels=[("BOWLS", [("Chicken Over Rice", "11.95"), ("Beef Over Rice", "12.95"), ("Falafel Over Rice", "10.95"), ("Everything Over Rice", "14.50"), ("Rice Over Rice", "6.00")], "white sauce is free. easy now."),
                ("WRAPS + SIDES", [("Chicken Wrap", "10.50"), ("Falafel Wrap", "9.75"), ("Hummus + Pita", "6.25"), ("Fries, in Disguise", "6.95"), ("Lentil Soup", "4.75")], "wait from here: 1 lecture"),
                ("SAUCE SCALE", [("White", "0"), ("Garlic", "1"), ("Green", "2"), ("Red", "7"), ("Red, Second Pump", "11"), ("Mint Lemonade", "4.25")], "scale goes to 5")]),
    "chicken": dict(
        name="cc.q CHICKEN", font="mont", tag="everyone else got copied", bg="#d99a1c", ink="#3b1f10", acc="#fff7e6", paper="#3a2114", text="#fff3d8", menu="mont2",
        panels=[("FRIED TWICE", [("Half Bird", "13.95"), ("Whole Bird", "24.95"), ("Wings x8", "12.50"), ("Boneless x10", "12.95"), ("Reply All Bucket", "39.00")], "25 min. worth it. sit down."),
                ("GLAZES", [("Soy Garlic", ""), ("Sweet Red", ""), ("Honey Butter", ""), ("Very Red", ""), ("Plain, Per My Last Email", "")], "pick two, regret one"),
                ("SIDES", [("Pickled Radish", "1.50"), ("Rice Cakes", "7.95"), ("Cheese Corn", "5.50"), ("Slaw", "3.25"), ("Kimchi Fries", "7.25"), ("Citron Soda", "3.50")], "extra napkins: attached")]),
    "burger": dict(
        name="BURGER PING", font="code", tag="item not found", bg="#17306b", ink="#7de3f4", acc="#f4f7ff", paper="#0e1c40", text="#c8f2fb", menu="code2",
        panels=[("GET /burger", [("200 OK Burger", "8.95"), ("301 Moved to Side", "9.25"), ("403 Cheese", "9.95"), ("409 Double Conflict", "11.95"), ("418 Veggie", "9.50"), ("404", "?.??")], "have you tried ordering again"),
                ("GET /sides", [("Fries", "3.95"), ("Curly {Fries}", "4.45"), ("Onion Loops x6", "4.75"), ("Null Salad", "0.00"), ("Merge Sauce", "0.75")], "sides may load slowly"),
                ("GET /shakes", [("Vanilla.js", "5.50"), ("Chocolate", "5.50"), ("Cookies (accept)", "5.95"), ("Cookies (decline)", "5.95"), ("Drip Coffee v2", "2.75")], "shake machine: 503")]),
    "bento": dict(
        name="YOSHINOWAY", font="playfair", tag="now showing: lunch", bg="#20181a", ink="#f3cf7a", acc="#b3262c", paper="#1f1517", text="#fbeccb", menu="arvo",
        panels=[("NOW SHOWING", [("Teriyaki: The Return", "12.95"), ("Katsu Me If You Can", "13.50"), ("Salmon, Actually", "15.25"), ("Tofu Fast", "11.50"), ("Curry On", "12.25")], "no talking during noodles"),
                ("SHORT FILMS", [("Onigiri", "3.75"), ("Gyoza x6", "6.50"), ("Miso, a Prequel", "3.25"), ("Edamame", "4.25"), ("Cucumber Roll", "5.95")], "all seats general admission"),
                ("SEQUELS", [("Extra Rice", "2.00"), ("Extra Extra Rice", "3.00"), ("Egg, Director's Cut", "1.75"), ("Matinee Bento (2-4)", "9.95"), ("Green Tea", "2.95")], "credits: the dishwasher")]),
    "coffee": dict(
        name="Starbukcs", font="lobster", tag="we will spell it wrong", bg="#25335a", ink="#f5ead2", acc="#c9905a", paper="#2a2c2b", text="#f3efe2", menu="comic",
        panels=[("MULTIPLE CHOICE", [("a) Drip", "2.95"), ("b) Latte", "4.95"), ("c) Mocha", "5.45"), ("d) All of the Above", "9.95"), ("e) Decaf (why)", "2.95")], "show your work"),
                ("ESSAY", [("Cold Brew, 5 pages", "4.75"), ("Double Spaced Shot", "3.25"), ("Extra Credit Foam", "0.75"), ("Pumpkin Appendix", "5.95"), ("Oat, Cited", "+0.80")], "closes when you cry"),
                ("SNACKS", [("Muffin", "3.95"), ("Bagel", "3.50"), ("Curved Croissant", "4.25"), ("Banana", "1.50"), ("Late Cookie (-10%)", "2.70")], "name on cup: approximate")]),
    "boba": dict(
        name="Gong Chalk", font="comforta", tag="sweetness out of 4.0", bg="#a78bc4", ink="#fffaf0", acc="#d2374a", paper="#33244a", text="#fff6ea", menu="comforta2",
        panels=[("REPORT CARD", [("Classic Milk Tea", "5.75"), ("Brown Sugar", "6.50"), ("Taro", "6.25"), ("Jasmine Green", "5.25"), ("Mango, Honors", "6.75"), ("Thai Tea", "5.95")], "see me after class"),
                ("SWEETNESS", [("4.0  dean's list", ""), ("3.0  regular", ""), ("2.0  you're fine", ""), ("1.0  office hours", ""), ("0.0  just tea", "")], "curves available"),
                ("ELECTIVES", [("Boba", "0.75"), ("Crystal Boba", "0.85"), ("Grass Jelly", "0.75"), ("Pudding", "0.85"), ("Cheese Foam", "1.25"), ("Fat Straw", "free")], "ice is a prerequisite")]),
    "poke": dict(
        name="Pokewaits", font="josefin", tag="true", bg="#e8745a", ink="#fff8ef", acc="#1f6f6b", paper="#123836", text="#f1fbf5", menu="josefin2",
        panels=[("SIZES", [("Small, Eventually", "11.95"), ("Regular, Soon", "13.95"), ("Large, One Day", "15.95"), ("Veggie, Any Minute", "10.95")], "good things etc."),
                ("SCOOPS", [("Tuna", ""), ("Salmon", ""), ("Shrimp", ""), ("Tofu", ""), ("Octopus", "+1"), ("Second Thoughts", "+0")], "staff blink about once an hour"),
                ("TOPPINGS", [("Mango", ""), ("Seaweed", ""), ("Cucumber", ""), ("Corn", ""), ("Crispy Onion", ""), ("Patience", "0.00")], "now serving: yesterday")]),
    "subs": dict(
        name="NOGO'S", font="archivo", tag="half a block from the good one", bg="#8c3b2e", ink="#fff4df", acc="#24507f", paper="#2b1510", text="#fff0d8", menu="archivo2",
        panels=[("BY THE INCH", [("3¼ inch", "5.25"), ("6½ inch", "8.95"), ("13 inch", "14.95"), ("One Mile", "ask")], "measured with a real ruler"),
                ("SUBS", [("No. 1 Turkey", ""), ("No. 2 Roast Beef", ""), ("No. 3 Italian-ish", ""), ("No. 3½ Meatball", ""), ("No. 4 Veggie", ""), ("No. 5 Tuna, Bravely", "")], "no. 6 left the band"),
                ("THE USUAL", [("Lettuce", ""), ("Tomato", ""), ("Onion", ""), ("Pickles", ""), ("Peppers", ""), ("All of It, Please", "")], "toasted? toasted.")]),
}
ORDER = list(SHOPS)
