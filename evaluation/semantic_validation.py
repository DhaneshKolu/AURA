"""Fixed conversational probes kept separate from the intent training set."""

# Every request follows two cited answers. Topic changes are intentional.
VALIDATION = {
    "overview": [
        "What's the point of the document in a nutshell?",
        "Haven't opened the file yet, fill me in.",
        "Write a short abstract of the text.",
        "Which broad areas does this set of notes span?",
        "Can I get a one minute recap of all of it?",
        "What's covered from start to finish?",
    ],
    "lesson": [
        "I'm finding this explanation hard to follow. Can we go over it slowly?",
        "Can you dig a little further and use an analogy?",
        "Assume I know absolutely nothing about this, help me out.",
        "Please work through a concrete case for a beginner.",
        "I'm confused about that whole argument, break it up for me.",
        "How would a teacher introduce all this to a kid?",
    ],
    "compare": [
        "Do they solve the same problem or different ones?",
        "List the differences between the last couple of subjects.",
        "Which of these alternatives is a better fit for streaming?",
        "Rate one against the other for me.",
        "Show me the trade-offs between them.",
        "Where do both approaches agree?",
    ],
    "follow": [
        "Does that have any drawbacks?",
        "Suppose we disable it. What could go wrong?",
        "Why does that work even on a slow link?",
        "Would that affect someone watching a movie?",
        "Is this still true in the reverse direction?",
        "Could I use it outside that situation?",
    ],
    "quiz": [
        "How about a round of questions to see if I'm ready?",
        "Check my understanding without showing me the solutions yet.",
        "Make an assessment using the material above.",
        "Can you help me practise by acting as an examiner?",
        "Set me a few exam questions, I'll solve them.",
        "Find out how well I know the topic.",
    ],
    "flashcards": [
        "I need front and back cards to drill these concepts.",
        "Could you put my definitions on flip cards?",
        "Make a new collection of study cards from the upload.",
        "Prepare a few question and answer pairs for spaced review.",
        "Anki style cards for the class please.",
        "Convert each of those key facts to a memory card.",
    ],
    "question": [
        "How is a database view different from a table?",
        "Who designed the first programmable computer?",
        "In Python what is a dictionary?",
        "Why would someone use a linked list for a queue?",
        "Are practice quizzes effective for learning?",
        "What does a summary statistic tell us?",
        "Why do data packets get lost?",
        "Who marks the final exam?",
        "Explain what gradient descent minimizes.",
        "Can a graph have negative weights?",
        "How are flashcards usually organised?",
        "What does the textbook say about matrices?",
    ],
}

# Each pair tests a specific retrieval distinction with independently worded
# distractors. All cases are scored against the entire passage pool.
CONTRASTS = [
    (
        "Which structure does not allow duplicate keys?",
        "A set does not allow duplicate keys.",
        "A multimap can store multiple values for duplicate keys.",
    ),
    (
        "Which transport offers no delivery guarantee?",
        "UDP sends datagrams without delivery guarantees.",
        "TCP guarantees ordered delivery over a connection.",
    ),
    (
        "Which traversal does NOT require a queue?",
        "Depth first traversal uses a stack instead of a queue.",
        "Breadth first traversal requires a queue to track vertices.",
    ),
    (
        "Where do B+ trees store their records?",
        "B+ tree records reside in linked leaf nodes.",
        "The internal nodes of a B+ tree only store search keys and pointers.",
    ),
    (
        "When is a schedule conflict serializable?",
        "A schedule is conflict serializable if its precedence graph has no cycle.",
        "A serial schedule executes transactions one at a time.",
    ),
    (
        "What does the L1 penalty encourage?",
        "L1 regularization encourages sparse weights.",
        "The L2 penalty shrinks large weights towards zero.",
    ),
    (
        "Which algorithm can handle negative edges?",
        "Bellman-Ford can handle graphs with negative edge weights.",
        "Dijkstra cannot handle negative edge weights.",
    ),
    (
        "What is the complexity of building a heap?",
        "Building a binary heap from an array requires linear time.",
        "A binary heap supports insertions in logarithmic time.",
    ),
]
