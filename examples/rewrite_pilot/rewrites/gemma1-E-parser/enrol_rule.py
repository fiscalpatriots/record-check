"""Reads the number of people enrolled or randomised from a trial abstract.
read(text) returns (number or None, reason, quoted words)."""
import re,html

def read(text):
    """
    Parses a text to extract the number of people enrolled or randomised.

    Args:
        text: The text to parse.

    Returns:
        A tuple containing:
            - The number of people enrolled or randomised (integer or None).
            - A reason for the result (string).
            - The quoted words that matched the pattern (string).
    """

    sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?)\s', text)
    words = []
    for sentence in sentences:
        words.extend(sentence.split())

    number = None
    reason = "no number found"
    quoted_words = ""

    for i in range(len(words)):
        word = words[i]
        # Simple number check
        if word.isdigit():
            try:
                num = int(word)
                number = num
                reason = "found a number"
                quoted_words = word
                break  # Stop after finding the first number
            except ValueError:
                pass

        # Check for patterns like "enrolled X patients"
        if word.lower() == "enrolled" or word.lower() == "randomized":
            if i + 1 < len(words):
                next_word = words[i + 1]
                if next_word.isdigit():
                    try:
                        num = int(next_word)
                        number = num
                        reason = "found number after enrolled/randomized"
                        quoted_words = word + " " + next_word
                        break
                    except ValueError:
                        pass
                elif re.match(r'\d+',next_word):
                    try:
                        num = int(next_word)
                        number = num
                        reason = "found number after enrolled/randomized"
                        quoted_words = word + " " + next_word
                        break
                    except ValueError:
                        pass


    return number, reason, quoted_words
