import unittest

from locatio.schema import Hackathon, Project, redact_secrets


class RedactSecretsTest(unittest.TestCase):
    def test_pasted_tokens_are_redacted(self):
        fake = {
            "mapbox": "pk.eyJ1IjoiZXhhbXBsZSIsImEiOiJjazEyMzQ1In0.AbCdEfGhIjKlMnOpQrStUv",
            "hf": "hf_" + "a" * 34,
            "openai": "sk-proj-" + "Ab1" * 10,
            "github": "ghp_" + "x" * 36,
            "aws": "AKIA" + "ABCDEFGHIJKLMNOP",
        }
        for name, secret in fake.items():
            with self.subTest(name):
                out = redact_secrets(f'the key is "{secret}" here')
                self.assertEqual(out, 'the key is "[REDACTED]" here')

    def test_ordinary_text_is_untouched(self):
        text = "A task-management app (sk-learn style) for desk-sharing; see https://github.com/a/hf_utils"
        self.assertEqual(redact_secrets(text), text)

    def test_project_redact_drops_links_with_tokens(self):
        p = Project(
            id="x:1", source="x", url="https://e.org/1", title="T",
            hackathon=Hackathon(id="x:h", name="H"),
            description="key hf_" + "b" * 34,
            links=["https://github.com/a/b", "https://api.example.com/?key=AIza" + "c" * 35],
        )
        p.redact()
        self.assertEqual(p.description, "key [REDACTED]")
        self.assertEqual(p.links, ["https://github.com/a/b"])


if __name__ == "__main__":
    unittest.main()
