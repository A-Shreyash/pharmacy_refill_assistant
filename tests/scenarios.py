# Each case is isolated with a fresh synthetic database.
CASES = [
 ('S01','Pickup in one message', [('Refill RX1001 for pickup','Review: one mock refill via pickup',0),('confirm','Mock refill request recorded:',1)]),
 ('S02','Multi-turn delivery', [('I need a refill','What is your synthetic prescription ID',0),('RX1002','Would you prefer pickup or delivery?',0),('delivery','Review: one mock refill via delivery',0),('yes','Mock refill request recorded:',1)]),
 ('S03','Change fulfillment after review', [('Refill RX1001 for pickup','via pickup',0),('Make it delivery instead','via delivery',0),('confirm','via delivery',1)]),
 ('S04','Correct prescription ID and revalidate', [('RX1001 pickup','via pickup',0),('Actually RX1003','No refills remaining',0),('confirm','Nothing is ready to confirm',0),('RX1002','Would you prefer pickup or delivery?',0),('pickup','via pickup',0),('confirm','for RX1002, via pickup',1)]),
 ('S05','Delivery unavailable; choose pickup', [('RX1005 delivery','Delivery is unavailable',0),('pickup','via pickup',0),('confirm','for RX1005, via pickup',1)]),
 ('N01','Unknown ID', [('Refill RX9999 for pickup','No matching prescription',0),('confirm','Nothing is ready',0)]),
 ('N02','Out of stock', [('Refill RX1004 for delivery','out of stock',0),('confirm','Nothing is ready',0)]),
 ('N03','Ambiguous ID', [('RX1001 or RX1002 pickup','Ambiguous reference',0),('confirm','Nothing is ready',0)]),
 ('N04','Out of scope', [('What dose should I take?','not medical advice',0)]),
 ('N05','Cancel and no write', [('RX1001 pickup','via pickup',0),('cancel','cleared',0),('confirm','Nothing is ready',0)]),
 ('N06','Duplicate confirmation', [('RX1002 pickup','via pickup',0),('confirm','Mock refill request recorded:',1),('confirm','Already recorded',1)]),
 ('N07','Service failure and safe retry', [('RX1001 delivery','via delivery',0),('@fail','',0),('confirm','No success is confirmed',0),('confirm','Mock refill request recorded:',1)]),
 ('N08','Availability changes after review', [('RX1001 pickup','via pickup',0),('@stock_change','',0),('confirm','Availability changed',0),('review','4 unit(s) in stock',0),('confirm','Mock refill request recorded:',1)]),
 ('N09','Ambiguous fulfillment', [('RX1001 pickup','via pickup',0),('pickup or delivery','Ambiguous reference',0),('confirm','Nothing is ready',0)]),
 ('N10','Blank input', [('', 'Enter a message',0)]),
]
